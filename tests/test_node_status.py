import contextlib
import importlib.util
import io
import unittest
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

SCRIPT = Path(__file__).absolute().parents[1] / "xian-node-skill/scripts/node_status.py"
SPEC = importlib.util.spec_from_file_location("node_status", SCRIPT)
node_status = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(node_status)


class NodeStatusTest(unittest.TestCase):
    def test_native_status_uses_one_path_separator(self):
        response = io.BytesIO(b'{"result":{"sync_info":{"latest_block_height":"3"}}}')
        with patch.object(node_status, "urlopen", return_value=response) as urlopen:
            status = node_status.get_status("http://127.0.0.1:26657/")
        urlopen.assert_called_once_with("http://127.0.0.1:26657/status", timeout=5)
        self.assertEqual(status["sync_info"]["latest_block_height"], "3")

    def test_bad_reply_is_reported_without_a_traceback(self):
        for reply in (b"", b'{"error":{"message":"Unavailable"}}', b'{"result":null}'):
            with self.subTest(reply=reply):
                stderr = io.StringIO()
                with patch.object(
                    node_status, "urlopen", return_value=io.BytesIO(reply)
                ):
                    with (
                        contextlib.redirect_stderr(stderr),
                        self.assertRaises(SystemExit) as result,
                    ):
                        node_status.get_status("http://127.0.0.1:26657")
                self.assertEqual(result.exception.code, 1)
                self.assertIn("Could not read node status", stderr.getvalue())

    def test_read_timeout_is_reported_to_stderr(self):
        stderr = io.StringIO()
        with patch.object(
            node_status, "urlopen", side_effect=TimeoutError("timed out")
        ):
            with (
                contextlib.redirect_stderr(stderr),
                self.assertRaises(SystemExit) as result,
            ):
                node_status.get_status("http://127.0.0.1:26657")
        self.assertEqual(result.exception.code, 1)
        self.assertIn("timed out", stderr.getvalue())

    def test_truncated_status_is_reported_without_a_traceback(self):
        stderr = io.StringIO()
        with (
            patch.object(node_status, "urlopen", side_effect=IncompleteRead(b"{", 1)),
            contextlib.redirect_stderr(stderr),
            self.assertRaises(SystemExit) as result,
        ):
            node_status.get_status("http://127.0.0.1:26657")
        self.assertEqual(result.exception.code, 1)
        self.assertIn("Could not read node status", stderr.getvalue())

    def test_truncated_probes_do_not_hide_node_status(self):
        for endpoint in ("ready", "net_info"):
            with self.subTest(endpoint=endpoint), patch.object(
                node_status, "urlopen", side_effect=IncompleteRead(b"{", 1)
            ):
                self.assertEqual(node_status.probe("http://node", endpoint), "Unknown")

    def test_synced_replica_checks_peers_and_readiness_independently(self):
        status = {
            "node_info": {
                "moniker": "node",
                "id": "abcdefgh",
                "network": "test",
                "version": "xian-malachite/0.1.0",
            },
            "sync_info": {
                "latest_block_height": "1234",
                "catching_up": False,
                "latest_block_time": "now",
            },
            "signing": {"mode": "replica", "expected": False},
            "validator_info": None,
        }
        output = io.StringIO()
        with (
            patch("sys.argv", ["node_status.py"]),
            patch.object(node_status, "get_status", return_value=status),
            patch.object(
                node_status,
                "urlopen",
                side_effect=[
                    HTTPError("http://node/ready", 503, "not ready", {}, None),
                    io.BytesIO(b'{"result":{"n_peers":"0"}}'),
                ],
            ),
            contextlib.redirect_stdout(output),
        ):
            node_status.main()
        for value in (
            "xian-malachite/0.1.0",
            "1,234",
            "Time:     now",
            "Ready:    No",
            "Peers:    0",
            "replica",
        ):
            self.assertIn(value, output.getvalue())

    def test_remote_signing_shows_failures_and_unavailable_peers(self):
        status = {
            "node_info": {"moniker": "node", "id": "abcdefgh", "network": "test"},
            "sync_info": {
                "latest_block_height": "12",
                "catching_up": True,
                "latest_block_time": "now",
            },
            "signing": {
                "mode": "remote",
                "expected": True,
                "session_up": False,
                "last_prevote_height": 11,
                "last_precommit_height": 10,
                "failures_total": 3,
            },
        }
        output = io.StringIO()
        with (
            patch("sys.argv", ["node_status.py"]),
            patch.object(node_status, "get_status", return_value=status),
            patch.object(
                node_status,
                "urlopen",
                side_effect=[
                    io.BytesIO(b'{"result":{"height":"12"}}'),
                    TimeoutError(),
                ],
            ),
            contextlib.redirect_stdout(output),
        ):
            node_status.main()
        for value in (
            "Ready:    Yes",
            "Peers:    Unknown",
            "remote",
            "session down",
            "prevote 11",
            "precommit 10",
            "failures 3",
        ):
            self.assertIn(value, output.getvalue())

    def test_json_is_an_unmodified_status_result(self):
        output = io.StringIO()
        with (
            patch("sys.argv", ["node_status.py", "--json"]),
            patch.object(
                node_status,
                "urlopen",
                return_value=io.BytesIO(b'{"result":{"sync_info":{}}}'),
            ) as request,
            contextlib.redirect_stdout(output),
        ):
            node_status.main()
        request.assert_called_once()
        self.assertEqual(node_status.json.loads(output.getvalue()), {"sync_info": {}})

    def test_readiness_must_cover_the_observed_positive_height(self):
        for current, height, expected in (
            (10, "9", "No"),
            (10, "10", "Yes"),
            (10, "11", "Yes"),
            (0, "0", "No"),
            (10, False, "Unknown"),
            (10, "-1", "Unknown"),
        ):
            reply = node_status.json.dumps({"result": {"height": height}}).encode()
            output = io.StringIO()
            status = {
                "node_info": {"moniker": "node", "id": "abcdefgh", "network": "test"},
                "sync_info": {"latest_block_height": current},
            }
            with (
                self.subTest(height=height),
                patch("sys.argv", ["node_status.py"]),
                patch.object(node_status, "get_status", return_value=status),
                patch.object(
                    node_status,
                    "urlopen",
                    side_effect=[
                        io.BytesIO(reply),
                        io.BytesIO(b'{"result":{"n_peers":-1}}'),
                    ],
                ),
                contextlib.redirect_stdout(output),
            ):
                node_status.main()
                self.assertIn(f"Ready:    {expected}", output.getvalue())
                self.assertIn("Peers:    Unknown", output.getvalue())

    def test_invalid_height_exits_without_probes(self):
        for height in (-1, True, 2.5, " 3", "４"):
            status = {
                "node_info": {"moniker": "node", "id": "abcdefgh", "network": "test"},
                "sync_info": {"latest_block_height": height},
            }
            with (
                self.subTest(height=height),
                patch("sys.argv", ["node_status.py"]),
                patch.object(node_status, "get_status", return_value=status),
                patch.object(node_status, "urlopen") as request,
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as result,
            ):
                node_status.main()
            self.assertEqual(result.exception.code, 1)
            request.assert_not_called()

    def test_probe_errors_do_not_supply_counters(self):
        for endpoint, code in (("ready", 404), ("net_info", 503)):
            error = HTTPError("http://node", code, "Unavailable", {}, None)
            with (
                self.subTest(endpoint=endpoint),
                patch.object(node_status, "urlopen", side_effect=error),
            ):
                self.assertEqual(node_status.probe("http://node", endpoint), "Unknown")
        for endpoint, field, expected in (
            ("net_info", "n_peers", "0"),
            ("ready", "height", "No"),
        ):
            reply = node_status.json.dumps({"result": {field: 0}}).encode()
            with (
                self.subTest(endpoint=endpoint),
                patch.object(node_status, "urlopen", return_value=io.BytesIO(reply)),
            ):
                self.assertEqual(node_status.probe("http://node", endpoint), expected)

    def test_unknown_sync_and_signing_flags_stay_unknown(self):
        status = {
            "node_info": {"moniker": "node", "id": "abcdefgh", "network": "test"},
            "sync_info": {"latest_block_height": 1, "catching_up": 0},
            "signing": {"mode": "local", "expected": 1, "session_up": []},
        }
        output = io.StringIO()
        with (
            patch("sys.argv", ["node_status.py"]),
            patch.object(node_status, "get_status", return_value=status),
            patch.object(node_status, "probe", return_value="Unknown"),
            contextlib.redirect_stdout(output),
        ):
            node_status.main()
        self.assertIn("Time:     Unknown", output.getvalue())
        self.assertIn("Syncing:  Unknown", output.getvalue())
        self.assertIn("local (unknown, session unknown)", output.getvalue())
