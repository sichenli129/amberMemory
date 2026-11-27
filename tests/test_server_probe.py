"""server_probe: running or not, without a real memory server."""

import socket
import unittest

from amber_memory import server_probe, settings
from tests.clikit import CliTestBase


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ProbeTests(CliTestBase):
    def test_nothing_listening_means_not_running(self):
        settings.set_server_port(self.paths, _free_port())
        self.assertEqual(server_probe.probe(self.paths), (False, None))

    def test_listening_without_a_token_is_running_with_unknown_state(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            settings.set_server_port(self.paths, listener.getsockname()[1])
            self.assertEqual(server_probe.probe(self.paths), (True, None))
            code, out = self.run_cli("server-status", human=False)
        self.assertEqual(code, 0)
        self.assertIn("unknown (no app token", out)


if __name__ == "__main__":
    unittest.main()
