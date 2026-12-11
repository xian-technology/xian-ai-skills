import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from unittest.mock import patch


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
                with patch.object(node_status, "urlopen", return_value=io.BytesIO(reply)):
                    with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as result:
                        node_status.get_status("http://127.0.0.1:26657")
                self.assertEqual(result.exception.code, 1)
                self.assertIn("Could not read node status", stderr.getvalue())

    def test_read_timeout_is_reported_to_stderr(self):
        stderr = io.StringIO()
        with patch.object(node_status, "urlopen", side_effect=TimeoutError("timed out")):
            with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as result:
                node_status.get_status("http://127.0.0.1:26657")
        self.assertEqual(result.exception.code, 1)
        self.assertIn("timed out", stderr.getvalue())
