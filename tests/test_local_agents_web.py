import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import Mock, patch

from core.ai_store import create_conversation, get_conversation, list_conversations, save_assistant_settings
from ui.local_agents_web import (
    LOCAL_AGENT_CHATS,
    LocalAgentChatHandler,
    open_local_agent_chat_web,
)


class LocalAgentWebTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "assistant_data.sqlite3"
        self.database_patch = patch("core.ai_store._database_path", return_value=self.database_path)
        self.database_patch.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalAgentChatHandler)
        self.server.agent_id = "openclaw"
        self.server.action_token = "test-action-token"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.database_patch.stop()
        self.temporary_directory.cleanup()

    def request(self, path, body=None, token=True):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {}
        if token:
            headers["X-SMR-Action-Token"] = "test-action-token"
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base_url + path, data=data, headers=headers)
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_agent_pages_use_distinct_ports_and_names(self):
        servers = {}
        threads = [Mock(), Mock(), Mock()]

        with patch("ui.local_agents_web._SERVERS", servers), patch(
            "ui.local_agents_web.ThreadingHTTPServer"
        ) as server_factory, patch(
            "ui.local_agents_web.threading.Thread", side_effect=threads
        ), patch("ui.local_agents_web.webbrowser.open", return_value=True):
            server_factory.side_effect = lambda address, handler: Mock(server_port=address[1])
            urls = {
                agent_id: open_local_agent_chat_web(agent_id)
                for agent_id in LOCAL_AGENT_CHATS
            }

        self.assertEqual(len(set(urls.values())), 3)
        self.assertEqual(
            urls,
            {
                "openclaw": "http://127.0.0.1:8768",
                "hermes": "http://127.0.0.1:8769",
                "codex": "http://127.0.0.1:8770",
            },
        )
        self.assertTrue(all(thread.start.call_count == 1 for thread in threads))

    def test_chat_history_and_obsidian_context_are_scoped_to_agent(self):
        status, created = self.request("/api/chats", {"title": "OpenClaw independiente"})
        self.assertEqual(status, 201)
        save_assistant_settings("openclaw", {"memory_enabled": True})

        response = {"message": {"content": "Respuesta local"}}
        notes = {
            "content": "Nota local del usuario.",
            "files": [{"path": "Notas_JARVIS/test.md", "title": "test"}],
        }
        with patch("ui.local_agents_web.find_relevant_obsidian_notes", return_value=notes), patch(
            "ui.local_agents_web.ollama_request", return_value=response,
        ) as model_request:
            status, result = self.request("/api/chat", {
                "conversation_id": created["id"],
                "model": "qwen3.5:4b",
                "message": "Resume mi nota",
            })

        self.assertEqual(status, 200)
        self.assertEqual(result["content"], "Respuesta local")
        self.assertEqual(result["memory_files"], notes["files"])
        self.assertIn("Nota local del usuario.", str(model_request.call_args.args[1]["messages"]))
        self.assertEqual(len(get_conversation("openclaw", created["id"])["messages"]), 2)
        self.assertEqual(list_conversations("hermes"), [])
        self.server.agent_id = "hermes"
        status, _result = self.request("/api/chats/" + created["id"])
        self.assertEqual(status, 404)

    def test_chat_mutations_require_the_page_token(self):
        status, result = self.request("/api/chats", {"title": "No autorizado"}, token=False)

        self.assertEqual(status, 403)
        self.assertIn("no autorizada", result["error"])

    def test_unknown_agent_is_rejected(self):
        with self.assertRaises(ValueError):
            open_local_agent_chat_web("unknown")


if __name__ == "__main__":
    unittest.main()
