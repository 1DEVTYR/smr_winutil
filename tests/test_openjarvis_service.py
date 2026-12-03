import json
import subprocess
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import URLError
from urllib.request import urlopen
from unittest.mock import Mock, patch

from ui.tab_ai import LocalWebHandler, ensure_openjarvis_service


class OpenJarvisModelDiscoveryTests(unittest.TestCase):
    def test_models_endpoint_lists_installed_ollama_models_directly(self):
        tags = {
            "models": [
                {"name": "qwen3.5:2b"},
                {"name": "llama3.2:1b"},
                {"name": ""},
                {"model": "missing-name"},
                None,
            ],
        }
        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalWebHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            with patch("ui.tab_ai.ensure_web_ollama_service") as ensure_ollama, patch(
                "ui.tab_ai.ollama_request",
                return_value=tags,
            ) as request, patch(
                "ui.tab_ai.ensure_openjarvis_service",
            ) as ensure_openjarvis, patch(
                "ui.tab_ai.openjarvis_request",
            ) as openjarvis_request:
                with urlopen(
                    f"http://127.0.0.1:{server.server_port}/api/models",
                    timeout=2,
                ) as response:
                    result = json.loads(response.read().decode("utf-8"))

            self.assertEqual(response.status, 200)
            self.assertEqual(result["models"], [
                {"name": "qwen3.5:2b"},
                {"name": "llama3.2:1b"},
            ])
            ensure_ollama.assert_called_once_with()
            request.assert_called_once_with("/api/tags")
            ensure_openjarvis.assert_not_called()
            openjarvis_request.assert_not_called()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_service_starts_when_jarvis_is_installed_outside_path(self):
        executable = r"C:\Users\test\AppData\Roaming\Python\Python313\Scripts\jarvis.exe"
        process = Mock()
        process.poll.return_value = None

        with patch("ui.tab_ai._OPENJARVIS_PROC", None), patch(
            "ui.tab_ai.openjarvis_request",
            side_effect=[URLError("server stopped"), {}],
        ), patch(
            "ui.tab_ai.find_openjarvis_executable",
            return_value=executable,
        ) as find_executable, patch(
            "ui.tab_ai.shutil.which",
            return_value=None,
        ), patch(
            "ui.tab_ai.ensure_web_ollama_service",
        ), patch(
            "ui.tab_ai.ollama_request",
            return_value={"models": [{"name": "qwen3.5:2b"}]},
        ), patch(
            "ui.tab_ai.subprocess.Popen",
            return_value=process,
        ) as start_server:
            ensure_openjarvis_service()

        find_executable.assert_called_once_with()
        self.assertEqual(start_server.call_args.args[0][0], executable)
        self.assertEqual(
            start_server.call_args.args[0][1:],
            [
                "serve", "--host", "127.0.0.1", "--port", "8000",
                "--engine", "ollama", "--agent", "simple",
                "--model", "qwen3.5:2b",
            ],
        )


if __name__ == "__main__":
    unittest.main()
