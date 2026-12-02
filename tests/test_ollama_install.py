import subprocess
import unittest
from urllib.error import URLError
from unittest.mock import patch

from ui.tab_claude import ClaudeCodeTab


class OllamaInstallTests(unittest.TestCase):
    def test_skips_winget_when_ollama_is_already_installed(self):
        with patch(
            "ui.tab_claude.find_ollama_executable",
            return_value=r"C:\Ollama\ollama.exe",
        ), patch("ui.tab_claude.subprocess.run") as run:
            result = ClaudeCodeTab._install_ollama_worker()

        self.assertIsNone(result)
        run.assert_not_called()

    def test_skips_winget_when_ollama_server_is_already_running(self):
        with patch("ui.tab_claude.find_ollama_executable", return_value=""), \
                patch("ui.tab_claude.ollama_request", return_value={"models": []}), \
                patch("ui.tab_claude.subprocess.run") as run:
            result = ClaudeCodeTab._install_ollama_worker()

        self.assertIsNone(result)
        run.assert_not_called()

    def test_sharing_violation_has_actionable_error(self):
        result = subprocess.CompletedProcess(
            args=["winget"],
            returncode=0x80070020,
            stdout="",
            stderr="0x80070020",
        )
        with patch("ui.tab_claude.find_ollama_executable", return_value=""), \
                patch(
                    "ui.tab_claude.ollama_request",
                    side_effect=URLError("Ollama no disponible"),
                ), patch("ui.tab_claude.shutil.which", return_value="winget"), \
                patch("ui.tab_claude.subprocess.run", return_value=result):
            with self.assertRaisesRegex(RuntimeError, "Cierra Ollama"):
                ClaudeCodeTab._install_ollama_worker()


if __name__ == "__main__":
    unittest.main()
