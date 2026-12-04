import json
import subprocess
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import URLError
from urllib.request import urlopen
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ui.tab_ai import (
    AILocalTab,
    LocalWebHandler,
    ensure_openjarvis_service,
    find_openjarvis_executable,
)


class OpenJarvisModelDiscoveryTests(unittest.TestCase):
    def test_frozen_app_uses_the_bundled_openjarvis_executable(self):
        executable = r"C:\SMR\jarvis.exe"
        with patch("ui.tab_ai.sys.frozen", True, create=True), patch(
            "ui.tab_ai.sys.executable",
            r"C:\SMR\SMR_WinUtil_v0.2.9.exe",
        ), patch("ui.tab_ai.os.path.isfile", return_value=True), patch(
            "ui.tab_ai.shutil.which",
        ) as which:
            self.assertEqual(find_openjarvis_executable(), executable)
        which.assert_not_called()

    def test_install_completion_does_not_open_browser_automatically(self):
        tab = object.__new__(AILocalTab)
        tab._model_select = Mock()
        tab._append_chat = Mock()
        tab._open_web_ui = Mock()
        tab.app = SimpleNamespace(log=Mock())

        tab._on_jarvis_installed("qwen2.5:0.5b")

        tab._model_select.set.assert_called_once_with("qwen2.5:0.5b")
        tab._open_web_ui.assert_not_called()
        tab._append_chat.assert_any_call(
            "JARVISBuild",
            "Cuando quieras abrir el chat en tu navegador, pulsa «Abrir chat web».",
        )

    def test_frozen_install_fails_actionably_if_bundled_engine_is_missing(self):
        tab = object.__new__(AILocalTab)
        with patch("ui.tab_ai.sys.frozen", True, create=True), patch(
            "ui.tab_ai.install_ollama_and_start",
            return_value=r"C:\Ollama\ollama.exe",
        ), patch(
            "ui.tab_ai.find_openjarvis_executable",
            return_value="",
        ), patch.object(tab, "_run") as run:
            with self.assertRaisesRegex(RuntimeError, "Extrae de nuevo el ZIP"):
                tab._install_jarvis_worker("qwen2.5:0.5b")
        run.assert_not_called()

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

    def test_service_uses_the_model_selected_during_installation(self):
        executable = r"C:\SMR\jarvis.exe"
        process = Mock()
        process.poll.return_value = None
        model = "qwen3.5:4b"

        with patch("ui.tab_ai._OPENJARVIS_PROC", None), patch(
            "ui.tab_ai.openjarvis_request",
            side_effect=[URLError("server stopped"), {}],
        ), patch(
            "ui.tab_ai.find_openjarvis_executable",
            return_value=executable,
        ), patch(
            "ui.tab_ai.ensure_web_ollama_service",
        ), patch(
            "ui.tab_ai.ollama_request",
            return_value={"models": [{"name": model}]},
        ), patch(
            "ui.tab_ai.subprocess.Popen",
            return_value=process,
        ) as start_server:
            ensure_openjarvis_service(model)

        self.assertIn("--model", start_server.call_args.args[0])
        self.assertEqual(start_server.call_args.args[0][-2:], ["--model", model])

    def test_install_download_starts_local_api_for_selected_model(self):
        tab = object.__new__(AILocalTab)
        tab.app = SimpleNamespace(log=Mock())
        model = "qwen3.5:4b"
        completed = subprocess.CompletedProcess(args=["ollama"], returncode=0)

        with patch(
            "ui.tab_ai.install_ollama_and_start",
            return_value=r"C:\Ollama\ollama.exe",
        ), patch(
            "ui.tab_ai.find_openjarvis_executable",
            return_value=r"C:\SMR\jarvis.exe",
        ), patch.object(tab, "_run", return_value=completed) as run, patch(
            "ui.tab_ai.ensure_openjarvis_service",
        ) as start_service:
            self.assertEqual(tab._install_jarvis_worker(model), model)

        run.assert_called_once_with(
            [r"C:\Ollama\ollama.exe", "pull", model], timeout=1800,
        )
        start_service.assert_called_once_with(model)


if __name__ == "__main__":
    unittest.main()
