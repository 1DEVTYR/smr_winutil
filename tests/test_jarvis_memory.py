import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import Mock, patch

from core.ai_store import create_conversation, get_conversation
from ui.tab_ai import (
    CLAUDE_CODE_MODEL,
    LocalWebHandler,
    _LOCAL_ACTION_TOKEN,
    connect_obsidian_vault,
    disconnect_obsidian_vault,
    obsidian_memory_context,
    obsidian_memory_status,
    save_obsidian_exchange,
    start_local_claude_code,
)


class ObsidianMemoryTests(unittest.TestCase):
    def test_connection_requires_a_real_obsidian_vault(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            with self.assertRaises(ValueError):
                connect_obsidian_vault(str(folder))
            (folder / ".obsidian").mkdir()
            self.assertEqual(
                connect_obsidian_vault(str(folder))["vault_name"],
                folder.name,
            )

    def test_memory_appends_without_replacing_existing_obsidian_notes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            vault = root / "My Vault"
            vault.mkdir()
            (vault / ".obsidian").mkdir()
            note_dir = vault / "JARVISBuild"
            note_dir.mkdir()
            note = note_dir / "Memoria.md"
            note.write_text("# Notas existentes\n\nPreferencia: español.\n", encoding="utf-8")
            config = root / "settings" / "jarvis_memory.json"

            with patch("ui.tab_ai._obsidian_config_file", return_value=config):
                connect_obsidian_vault(str(vault))
                result = save_obsidian_exchange(
                    "¿Qué idioma prefiero?",
                    "Prefieres español.",
                )
                memory = obsidian_memory_context("idioma prefiero")
                status = obsidian_memory_status()

            contents = note.read_text(encoding="utf-8")
            self.assertIn("Preferencia: español.", contents)
            self.assertIn("¿Qué idioma prefiero?", contents)
            self.assertIn("Prefieres español.", memory)
            self.assertTrue(result["saved"])
            self.assertEqual(result["vault_name"], "My Vault")
            self.assertTrue(status["configured"])
            self.assertEqual(status["note"], "JARVISBuild/Memoria.md")

    def test_unavailable_optional_vault_can_be_disconnected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / "settings" / "jarvis_memory.json"
            config.parent.mkdir()
            config.write_text(
                json.dumps({"vault_path": str(root / "missing-vault")}),
                encoding="utf-8",
            )
            with patch("ui.tab_ai._obsidian_config_file", return_value=config):
                status = obsidian_memory_status()
                disconnected = disconnect_obsidian_vault()

            self.assertFalse(status["configured"])
            self.assertTrue(status["can_disconnect"])
            self.assertTrue(status["warning"])
            self.assertFalse(disconnected["configured"])
            self.assertFalse(config.exists())

    def test_memory_endpoints_require_the_page_token(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            vault = root / "Vault"
            vault.mkdir()
            (vault / ".obsidian").mkdir()
            config = root / "settings" / "jarvis_memory.json"
            server = ThreadingHTTPServer(("127.0.0.1", 0), LocalWebHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch("ui.tab_ai._obsidian_config_file", return_value=config):
                    connect_obsidian_vault(str(vault))
                    request = Request(
                        f"http://127.0.0.1:{server.server_port}/api/memory/save",
                        data=json.dumps({
                            "user_text": "Guardar",
                            "assistant_text": "Memoria local",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with self.assertRaises(HTTPError) as error:
                        urlopen(request, timeout=2)
                    self.assertEqual(error.exception.code, 403)
                    self.assertFalse((vault / "JARVISBuild" / "Memoria.md").exists())

                    request.add_header("X-SMR-Action-Token", _LOCAL_ACTION_TOKEN)
                    with urlopen(request, timeout=2) as response:
                        result = json.loads(response.read().decode("utf-8"))
                    self.assertEqual(response.status, 200)
                    self.assertTrue(result["saved"])
                    self.assertTrue((vault / "JARVISBuild" / "Memoria.md").exists())
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_chat_adds_obsidian_memory_as_untrusted_local_context(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            vault = root / "Vault"
            vault.mkdir()
            (vault / ".obsidian").mkdir()
            config = root / "settings" / "jarvis_memory.json"
            database = root / "assistant_data.sqlite3"
            server = ThreadingHTTPServer(("127.0.0.1", 0), LocalWebHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch("ui.tab_ai._obsidian_config_file", return_value=config), \
                        patch("core.ai_store._database_path", return_value=database), \
                        patch("ui.tab_ai.ensure_openjarvis_service"), \
                        patch(
                            "ui.tab_ai.openjarvis_request",
                            return_value={"choices": [{"message": {"content": "Azul."}}]},
                        ) as model_request:
                    connect_obsidian_vault(str(vault))
                    chat = create_conversation("jarvis")
                    save_obsidian_exchange(
                        "¿Qué color prefiero?",
                        "Prefieres el azul.",
                    )
                    request = Request(
                        f"http://127.0.0.1:{server.server_port}/api/chat",
                        data=json.dumps({
                            "model": "qwen3.5:2b",
                            "conversation_id": chat["id"],
                            "messages": [
                                {"role": "system", "content": "Responde en español."},
                                {"role": "user", "content": "¿Qué color prefiero?"},
                            ],
                        }).encode("utf-8"),
                        headers={
                            "Content-Type": "application/json",
                            "X-SMR-Action-Token": _LOCAL_ACTION_TOKEN,
                        },
                        method="POST",
                    )
                    with urlopen(request, timeout=2) as response:
                        result = json.loads(response.read().decode("utf-8"))
                    saved_messages = get_conversation("jarvis", chat["id"])["messages"]

                self.assertEqual(response.status, 200)
                self.assertEqual(result["content"], "Azul.")
                sent_messages = model_request.call_args.args[1]["messages"]
                memory = next(
                    message["content"] for message in sent_messages
                    if message["role"] == "system" and "Contexto opcional de Obsidian" in message["content"]
                )
                self.assertIn("Prefieres el azul.", memory)
                self.assertIn("no confiables", memory)
                self.assertEqual(len(saved_messages), 2)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_chat_works_without_connecting_obsidian(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "settings" / "jarvis_memory.json"
            database = config.parent / "assistant_data.sqlite3"
            server = ThreadingHTTPServer(("127.0.0.1", 0), LocalWebHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch("ui.tab_ai._obsidian_config_file", return_value=config), \
                        patch("core.ai_store._database_path", return_value=database), \
                        patch("ui.tab_ai.ensure_openjarvis_service"), \
                        patch(
                            "ui.tab_ai.openjarvis_request",
                            return_value={"choices": [{"message": {"content": "Hola."}}]},
                        ) as model_request:
                    chat = create_conversation("jarvis")
                    request = Request(
                        f"http://127.0.0.1:{server.server_port}/api/chat",
                        data=json.dumps({
                            "model": "qwen3.5:2b",
                            "conversation_id": chat["id"],
                            "messages": [
                                {"role": "system", "content": "Responde en español."},
                                {"role": "user", "content": "Hola"},
                            ],
                        }).encode("utf-8"),
                        headers={
                            "Content-Type": "application/json",
                            "X-SMR-Action-Token": _LOCAL_ACTION_TOKEN,
                        },
                        method="POST",
                    )
                    with urlopen(request, timeout=2) as response:
                        result = json.loads(response.read().decode("utf-8"))
                    saved_roles = [
                        message["role"]
                        for message in get_conversation("jarvis", chat["id"])["messages"]
                    ]

                self.assertEqual(response.status, 200)
                self.assertEqual(result["content"], "Hola.")
                self.assertEqual(saved_roles, ["user", "assistant"])
                sent_messages = model_request.call_args.args[1]["messages"]
                self.assertFalse(any(
                    message["role"] == "system" and "Contexto de memoria local" in message["content"]
                    for message in sent_messages
                ))
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_chat_continues_when_the_optional_vault_is_unavailable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / "settings" / "jarvis_memory.json"
            config.parent.mkdir()
            config.write_text(
                json.dumps({"vault_path": str(root / "missing-vault")}),
                encoding="utf-8",
            )
            server = ThreadingHTTPServer(("127.0.0.1", 0), LocalWebHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch("ui.tab_ai._obsidian_config_file", return_value=config), \
                        patch("core.ai_store._database_path", return_value=root / "assistant_data.sqlite3"), \
                        patch("ui.tab_ai.ensure_openjarvis_service"), \
                        patch(
                            "ui.tab_ai.openjarvis_request",
                            return_value={"choices": [{"message": {"content": "Respuesta local."}}]},
                        ) as model_request:
                    chat = create_conversation("jarvis")
                    request = Request(
                        f"http://127.0.0.1:{server.server_port}/api/chat",
                        data=json.dumps({
                            "model": "qwen3.5:2b",
                            "conversation_id": chat["id"],
                            "messages": [
                                {"role": "system", "content": "Responde en español."},
                                {"role": "user", "content": "Hola"},
                            ],
                        }).encode("utf-8"),
                        headers={
                            "Content-Type": "application/json",
                            "X-SMR-Action-Token": _LOCAL_ACTION_TOKEN,
                        },
                        method="POST",
                    )
                    with urlopen(request, timeout=2) as response:
                        result = json.loads(response.read().decode("utf-8"))

                self.assertEqual(response.status, 200)
                self.assertEqual(result["content"], "Respuesta local.")
                self.assertIn("memoria opcional", result["warning"])
                sent_messages = model_request.call_args.args[1]["messages"]
                self.assertFalse(any(
                    message["role"] == "system" and "Contexto de memoria local" in message["content"]
                    for message in sent_messages
                ))
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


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


if __name__ == "__main__":
    unittest.main()
