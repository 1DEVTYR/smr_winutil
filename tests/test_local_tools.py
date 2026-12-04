import os
import subprocess
import unittest
from unittest.mock import Mock, patch

from ui.tab_local_tools import (
    build_n8n_environment,
    start_n8n_local,
)


class LocalToolsTests(unittest.TestCase):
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
