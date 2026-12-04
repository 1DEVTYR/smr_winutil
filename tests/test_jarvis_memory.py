import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import Mock, patch

from core.ai_store import (
    create_conversation,
    get_assistant_settings,
    get_conversation,
    save_assistant_settings,
)
from core.jarvis_memory import (
    archive_obsidian_session,
    connect_obsidian_vault,
    find_relevant_obsidian_notes,
    list_obsidian_notes,
    obsidian_memory_status,
    read_obsidian_note,
    save_obsidian_memory,
)
from ui.tab_ai import (
    CLAUDE_CODE_MODEL,
    LocalWebHandler,
    _LOCAL_ACTION_TOKEN,
    start_local_claude_code,
)


class ObsidianMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.vault = self.root / "Vault"
        self.config = self.root / "settings" / "jarvis_memory.json"
        self.database = self.root / "settings" / "assistant_data.sqlite3"
        self.patches = [
            patch("core.jarvis_memory.APP_DIR", str(self.root)),
            patch("core.jarvis_memory._config_file", return_value=self.config),
            patch("core.ai_store._database_path", return_value=self.database),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    @staticmethod
    def metadata(_content, _model, purpose):
        title = "Resumen de sesión" if purpose == "archive" else "Preferencia de idioma"
        return {
            "title": title,
            "summary": "- La preferencia principal es el español.",
            "tags": ["jarvis", "memoria", "idioma"],
        }

    def start_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalWebHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def request(self, server, path, body=None, token=True):
        headers = {}
        method = "GET"
        data = None
        if body is not None:
            method = "POST"
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["X-SMR-Action-Token"] = _LOCAL_ACTION_TOKEN
        request = Request(
            f"http://127.0.0.1:{server.server_port}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        with urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def test_default_vault_and_required_subfolders_are_created(self):
        status = obsidian_memory_status()
        default_vault = self.root / "obsidian_memory"
        self.assertEqual(Path(status["vault_path"]), default_vault)
        self.assertTrue((default_vault / ".obsidian").is_dir())
        self.assertTrue((default_vault / "Notas_JARVIS").is_dir())
        self.assertTrue((default_vault / "Sesiones").is_dir())

    def test_memory_writes_frontmatter_without_replacing_existing_notes(self):
        connect_obsidian_vault(str(self.vault))
        existing = self.vault / "JARVISBuild" / "Memoria.md"
        existing.parent.mkdir(exist_ok=True)
        existing.write_text("# Memoria anterior\n\nPrefiere español.\n", encoding="utf-8")

        with patch("ui.tab_ai._generate_memory_metadata", side_effect=self.metadata):
            from ui.tab_ai import save_obsidian_exchange

            result = save_obsidian_exchange(
                "¿Qué idioma prefiero?",
                "Prefieres español.",
                "qwen3.5:2b",
            )

        note = self.vault / result["note"]
        contents = note.read_text(encoding="utf-8")
        self.assertTrue(result["saved"])
        self.assertEqual(result["vault_name"], "Vault")
        self.assertTrue(result["note"].startswith("Notas_JARVIS/"))
        self.assertTrue(contents.startswith("---\n"))
        self.assertIn('modelo: "qwen3.5:2b"', contents)
        self.assertEqual(json.loads(contents.splitlines()[4][6:]), ["jarvis", "memoria", "idioma"])
        self.assertTrue(existing.exists())
        self.assertIn("español", find_relevant_obsidian_notes("idioma español")["content"].lower())

    def test_retrieval_returns_only_notes_matching_the_query(self):
        connect_obsidian_vault(str(self.vault))
        notes = self.vault / "Notas_JARVIS"
        (notes / "idioma.md").write_text(
            "# Idioma\n\nPrefiero responder siempre en español.\n", encoding="utf-8",
        )
        (notes / "comida.md").write_text(
            "# Comida\n\nMe gusta la pizza de verduras.\n", encoding="utf-8",
        )

        result = find_relevant_obsidian_notes("¿Qué idioma prefiero?")

        self.assertIn("Notas_JARVIS/idioma.md", result["content"])
        self.assertNotIn("Notas_JARVIS/comida.md", result["content"])
        self.assertEqual([item["path"] for item in result["files"]], ["Notas_JARVIS/idioma.md"])

    def test_daily_archive_is_idempotent_for_a_session(self):
        connect_obsidian_vault(str(self.vault))
        first = archive_obsidian_session(
            "session-1", "Usuario: hola\nJARVIS: buenas", "qwen3.5:2b", self.metadata,
        )
        again = archive_obsidian_session(
            "session-1", "Usuario: hola\nJARVIS: buenas", "qwen3.5:2b", self.metadata,
        )

        self.assertEqual(first["note"], again["note"])
        self.assertFalse(first["already_archived"])
        self.assertTrue(again["already_archived"])
        self.assertEqual(len(list((self.vault / "Sesiones").glob("*.md"))), 1)

    def test_note_preview_rejects_paths_outside_the_vault(self):
        connect_obsidian_vault(str(self.vault))
        with self.assertRaises(ValueError):
            read_obsidian_note("../secrets.md")

    def test_settings_are_persisted_and_validated_in_sqlite(self):
        saved = save_assistant_settings("jarvis", {
            "model": "qwen3.5:2b",
            "language": "en-US",
            "auto_speak": False,
            "memory_enabled": True,
        })

        self.assertEqual(get_assistant_settings("jarvis"), saved)
        self.assertEqual(saved["model"], "qwen3.5:2b")
        self.assertEqual(saved["language"], "en-US")
        self.assertFalse(saved["auto_speak"])
        self.assertTrue(saved["memory_enabled"])
        with self.assertRaises(ValueError):
            save_assistant_settings("jarvis", {"language": "xx-XX"})

    def test_memory_endpoints_require_the_page_token(self):
        connect_obsidian_vault(str(self.vault))
        server = self.start_server()
        with self.assertRaises(HTTPError) as error:
            self.request(server, "/api/memory/list", token=False)
        self.assertEqual(error.exception.code, 403)

        with patch("ui.tab_ai._generate_memory_metadata", side_effect=self.metadata):
            status, result = self.request(server, "/api/memory/save", {
                "content": "El usuario prefiere español.",
                "model": "qwen3.5:2b",
            })

        self.assertEqual(status, 200)
        self.assertTrue(result["saved"])
        self.assertTrue((self.vault / result["note"]).is_file())
        status, notes = self.request(server, "/api/memory/list")
        self.assertEqual(status, 200)
        self.assertEqual(len(notes["notes"]), 1)

    def test_chat_uses_relevant_obsidian_context_only_when_enabled(self):
        connect_obsidian_vault(str(self.vault))
        note_dir = self.vault / "Notas_JARVIS"
        (note_dir / "preferencia.md").write_text(
            "# Preferencia\n\nPrefiero el color azul.\n", encoding="utf-8",
        )
        chat = create_conversation("jarvis")
        server = self.start_server()
        with patch("ui.tab_ai.ensure_openjarvis_service"), patch(
            "ui.tab_ai.openjarvis_request",
            return_value={"choices": [{"message": {"content": "Azul."}}]},
        ) as model_request:
            status, result = self.request(server, "/api/chat", {
                "model": "qwen3.5:2b",
                "conversation_id": chat["id"],
                "memory_enabled": True,
                "messages": [
                    {"role": "system", "content": "Responde en español."},
                    {"role": "user", "content": "¿Qué color prefiero?"},
                ],
            })

        self.assertEqual(status, 200)
        self.assertEqual(result["content"], "Azul.")
        self.assertEqual(result["memory_files"][0]["path"], "Notas_JARVIS/preferencia.md")
        sent = model_request.call_args.args[1]["messages"]
        self.assertTrue(any(
            message["role"] == "system" and "Contexto de Obsidian" in message["content"]
            and "Prefiero el color azul" in message["content"]
            for message in sent
        ))
        self.assertEqual(len(get_conversation("jarvis", chat["id"])["messages"]), 2)

    def test_chat_continues_and_reports_when_memory_read_fails(self):
        chat = create_conversation("jarvis")
        server = self.start_server()
        with patch("ui.tab_ai.find_relevant_obsidian_notes", side_effect=RuntimeError("vault offline")), \
                patch("ui.tab_ai.ensure_openjarvis_service"), patch(
                    "ui.tab_ai.openjarvis_request",
                    return_value={"choices": [{"message": {"content": "Respuesta local."}}]},
                ):
            status, result = self.request(server, "/api/chat", {
                "model": "qwen3.5:2b",
                "conversation_id": chat["id"],
                "memory_enabled": True,
                "messages": [{"role": "user", "content": "Hola"}],
            })

        self.assertEqual(status, 200)
        self.assertEqual(result["content"], "Respuesta local.")
        self.assertIn("vault offline", result["warning"])
        self.assertEqual(result["memory_files"], [])


class ClaudeCodeLaunchTests(unittest.TestCase):
    def test_launcher_starts_the_local_client_with_its_own_model(self):
        process = Mock(pid=4321)
        with patch("ui.tab_ai._CLAUDE_PROCESS", None), \
                patch(
                    "ui.tab_ai.find_claude_code_executable",
                    return_value=r"C:\Claude\claude.exe",
                ), \
                patch(
                    "ui.tab_ai.find_ollama_executable",
                    return_value=r"C:\Ollama\ollama.exe",
                ), \
                patch("ui.tab_ai.ensure_web_ollama_service") as ensure_ollama, \
                patch(
                    "ui.tab_ai.ollama_request",
                    return_value={"models": [{"name": CLAUDE_CODE_MODEL}]},
                ), \
                patch("ui.tab_ai.subprocess.Popen", return_value=process) as launch:
            result = start_local_claude_code()

        self.assertEqual(result, {
            "pid": 4321,
            "model": CLAUDE_CODE_MODEL,
            "already_running": False,
        })
        ensure_ollama.assert_called_once_with()
        self.assertEqual(
            launch.call_args.args[0],
            [r"C:\Ollama\ollama.exe", "launch", "claude", "--model", CLAUDE_CODE_MODEL],
        )

    def test_launcher_uses_the_selected_workspace(self):
        process = Mock()
        process.pid = 4321
        process.poll.return_value = None
        workspace = r"C:\Projects\local-agent"

        with patch("ui.tab_ai._CLAUDE_PROCESS", None), patch(
            "ui.tab_ai.find_claude_code_executable",
            return_value=r"C:\Claude\claude.exe",
        ), patch(
            "ui.tab_ai.find_ollama_executable",
            return_value=r"C:\Ollama\ollama.exe",
        ), patch("ui.tab_ai.ensure_web_ollama_service"), patch(
            "ui.tab_ai.ollama_request",
            return_value={"models": [{"name": CLAUDE_CODE_MODEL}]},
        ), patch(
            "ui.tab_ai.subprocess.Popen",
            return_value=process,
        ) as launch:
            start_local_claude_code(workspace)

        self.assertEqual(launch.call_args.kwargs["cwd"], workspace)


if __name__ == "__main__":
    unittest.main()
