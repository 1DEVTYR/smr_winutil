import os
import subprocess
import unittest
from unittest.mock import ANY, Mock, patch

from ui.tab_local_tools import (
    build_n8n_environment,
    start_n8n_local,
)
from ui.tab_ai import open_local_chat_web


class LocalToolsTests(unittest.TestCase):
    def test_open_local_chat_web_starts_loopback_server_once(self):
        server = Mock()
        thread = Mock()

        with patch("ui.tab_ai._LOCAL_WEB_SERVER", None), patch(
            "ui.tab_ai._LOCAL_WEB_THREAD", None
        ), patch("ui.tab_ai.ThreadingHTTPServer", return_value=server) as server_factory, patch(
            "ui.tab_ai.threading.Thread", return_value=thread
        ) as thread_factory, patch(
            "ui.tab_ai.webbrowser.open", return_value=True
        ) as browser_open:
            first_url = open_local_chat_web()
            second_url = open_local_chat_web()

        self.assertEqual(first_url, "http://127.0.0.1:8765")
        self.assertEqual(second_url, first_url)
        server_factory.assert_called_once_with(("127.0.0.1", 8765), ANY)
        thread_factory.assert_called_once()
        thread.start.assert_called_once_with()
        self.assertEqual(browser_open.call_count, 2)

    def test_n8n_environment_is_bound_to_loopback(self):
        configured = build_n8n_environment({
            "N8N_LISTEN_ADDRESS": "0.0.0.0",
            "PATH": os.environ.get("PATH", ""),
        })

        self.assertEqual(configured["N8N_LISTEN_ADDRESS"], "127.0.0.1")
        self.assertEqual(configured["N8N_HOST"], "127.0.0.1")
        self.assertEqual(configured["N8N_PORT"], "5678")

    def test_start_n8n_uses_loopback_configuration(self):
        process = Mock()
        process.poll.return_value = None

        with patch("ui.tab_local_tools.is_n8n_available", side_effect=[False, True]), patch(
            "ui.tab_local_tools.find_n8n_executable",
            return_value=r"C:\Users\test\AppData\Roaming\npm\n8n.cmd",
        ), patch(
            "ui.tab_local_tools.start_local_cli",
            return_value=process,
        ) as launch, patch("ui.tab_local_tools.time.sleep"):
            result = start_n8n_local()

        self.assertIs(result, process)
        self.assertEqual(launch.call_args.args[1], ["start"])
        self.assertEqual(
            launch.call_args.kwargs["env"]["N8N_LISTEN_ADDRESS"],
            "127.0.0.1",
        )


if __name__ == "__main__":
    unittest.main()
