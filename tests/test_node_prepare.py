"""Parse the published command with the real CLI without invoking a handler."""

import argparse
import os
import shlex
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = Path(os.environ.get("XIAN_WORKSPACE", ROOT.parent))


class PrepareExample(unittest.TestCase):
    def test_prepare_command(self):
        cli = WORKSPACE / "xian-cli/src"
        runtime = WORKSPACE / "xian-contracting/packages/xian-runtime-types/src"
        if not (cli.is_dir() and runtime.is_dir()) and "XIAN_WORKSPACE" not in os.environ:
            self.skipTest("requires CLI and runtime siblings")
        original = sys.path[:]
        self.addCleanup(setattr, sys, "path", original)
        sys.path[:0] = [str(cli), str(runtime)]
        from xian_cli.commands.malachite import register_malachite_commands

        guide = (ROOT / "xian-node-skill/SKILL.md").read_text()
        start = guide.index("xian node malachite prepare ")
        command = guide[start:].split("```", 1)[0].replace("\\\n", "")
        args = shlex.split(command.replace("$PRIVATE_IP", "10.0.0.1"))
        parser = argparse.ArgumentParser()
        register_malachite_commands(parser.add_subparsers(required=True))
        parsed = parser.parse_args(args[2:])
        self.assertEqual(parsed.peer_tls_key, Path("$PEER_TLS_KEY"))
        self.assertEqual(parsed.peer_roster, Path("$PEER_ROSTER"))
        self.assertEqual(parsed.network_key, Path("$NETWORK_KEY"))
