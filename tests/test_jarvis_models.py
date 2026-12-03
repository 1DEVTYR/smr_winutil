import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen
from unittest.mock import patch

from ui.tab_ai import LocalWebHandler


class InstalledOllamaModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalWebHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_model_endpoint_uses_installed_ollama_models(self):
        tags = {
            "models": [
                {"name": "qwen3.5:2b"},
                {"name": "llama3.2:1b"},
                {"name": ""},
                {"model": "missing-name"},
                None,
            ],
        }
        with patch("ui.tab_ai.ensure_web_ollama_service") as ensure_service, \
                patch("ui.tab_ai.ollama_request", return_value=tags) as request, \
                patch("ui.tab_ai.openjarvis_request") as openjarvis_request:
            with urlopen(self.base_url + "/api/models", timeout=2) as response:
                result = json.loads(response.read().decode("utf-8"))

        self.assertEqual(response.status, 200)
        self.assertEqual(result["models"], [
            {"name": "qwen3.5:2b"},
            {"name": "llama3.2:1b"},
        ])
        ensure_service.assert_called_once_with()
        request.assert_called_once_with("/api/tags")
        openjarvis_request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
