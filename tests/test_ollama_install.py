import subprocess
import unittest
from urllib.error import URLError
from unittest.mock import patch

from ui.tab_ai import find_winget_executable, install_ollama_and_start
from ui.tab_claude import ClaudeCodeTab


class OllamaInstallTests(unittest.TestCase):
    def test_starts_installed_ollama_before_reporting_success(self):
        executable = r"C:\Ollama\ollama.exe"
        with patch(
            "ui.tab_ai.find_ollama_executable", return_value=executable,
        ), patch(
            "ui.tab_ai.ensure_web_ollama_service",
        ) as start_server, patch("ui.tab_ai.subprocess.run") as run:
            result = install_ollama_and_start()

        self.assertEqual(result, executable)
        start_server.assert_called_once_with()
        run.assert_not_called()

    def test_installs_with_winget_and_starts_server(self):
        executable = r"C:\Ollama\ollama.exe"
        result = subprocess.CompletedProcess(args=["winget"], returncode=0)
        with patch(
            "ui.tab_ai.find_ollama_executable", side_effect=["", executable],
        ), patch(
            "ui.tab_ai.ollama_request", side_effect=URLError("not running"),
        ), patch(
            "ui.tab_ai.find_winget_executable", return_value="winget.exe",
        ), patch(
            "ui.tab_ai.subprocess.run", return_value=result,
        ) as run, patch(
            "ui.tab_ai.ensure_web_ollama_service",
        ) as start_server:
            installed_executable = install_ollama_and_start()

        self.assertEqual(installed_executable, executable)
        self.assertEqual(run.call_args.args[0][:4], [
            "winget.exe", "install", "--id", "Ollama.Ollama",
        ])
        start_server.assert_called_once_with()

    def test_missing_winget_explains_manual_install(self):
        with patch(
            "ui.tab_ai.find_ollama_executable", return_value="",
        ), patch(
            "ui.tab_ai.ollama_request", side_effect=URLError("not running"),
        ), patch("ui.tab_ai.find_winget_executable", return_value=""):
            with self.assertRaisesRegex(RuntimeError, r"ollama\.com/download"):
                install_ollama_and_start()

    def test_detects_ollama_server_without_executable(self):
        with patch(
            "ui.tab_ai.find_ollama_executable", return_value="",
        ), patch(
            "ui.tab_ai.ollama_request", return_value={"models": []},
        ):
            with self.assertRaisesRegex(RuntimeError, "Reinstala Ollama"):
                install_ollama_and_start()

    def test_finds_winget_in_windows_app_execution_alias_path(self):
        local_app_data = r"C:\Users\test\AppData\Local"
        expected = local_app_data + r"\Microsoft\WindowsApps\winget.exe"
        with patch(
            "ui.tab_ai.shutil.which", return_value="",
        ), patch.dict(
            "ui.tab_ai.os.environ", {"LOCALAPPDATA": local_app_data},
        ), patch(
            "ui.tab_ai.os.path.isfile", return_value=True,
        ):
            self.assertEqual(find_winget_executable(), expected)

    def test_winget_failure_includes_actionable_sharing_violation(self):
        result = subprocess.CompletedProcess(
            args=["winget"],
            returncode=0x80070020,
            stdout="",
            stderr="0x80070020",
        )
        with patch(
            "ui.tab_ai.find_ollama_executable", return_value="",
        ), patch(
            "ui.tab_ai.ollama_request", side_effect=URLError("not running"),
        ), patch(
            "ui.tab_ai.find_winget_executable", return_value="winget",
        ), patch("ui.tab_ai.subprocess.run", return_value=result):
            with self.assertRaisesRegex(RuntimeError, "Cierra Ollama"):
                install_ollama_and_start()

    def test_generic_winget_failure_includes_manual_download(self):
        result = subprocess.CompletedProcess(
            args=["winget"],
            returncode=1,
            stdout="",
            stderr="App Installer is unavailable",
        )
        with patch(
            "ui.tab_ai.find_ollama_executable", return_value="",
        ), patch(
            "ui.tab_ai.ollama_request", side_effect=URLError("not running"),
        ), patch(
            "ui.tab_ai.find_winget_executable", return_value="winget",
        ), patch("ui.tab_ai.subprocess.run", return_value=result):
            with self.assertRaisesRegex(RuntimeError, "ollama.com/download") as error:
                install_ollama_and_start()

        self.assertIn("App Installer is unavailable", str(error.exception))

    def test_claude_tab_uses_shared_installation_check(self):
        executable = r"C:\Ollama\ollama.exe"
        with patch(
            "ui.tab_claude.install_ollama_and_start", return_value=executable,
        ) as install:
            result = ClaudeCodeTab._install_ollama_worker()

        self.assertEqual(result, executable)
        install.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
