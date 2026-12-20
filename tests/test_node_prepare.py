"""Parse published operator commands with the real CLI without invoking handlers."""

import argparse
import os
import shlex
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = Path(os.environ.get("XIAN_WORKSPACE", ROOT.parent))


class OperatorExamples(unittest.TestCase):
    def setUp(self):
        cli = WORKSPACE / "xian-cli/src"
        runtime = WORKSPACE / "xian-contracting/packages/xian-runtime-types/src"
        if (
            not (cli.is_dir() and runtime.is_dir())
            and "XIAN_WORKSPACE" not in os.environ
        ):
            self.skipTest("requires CLI and runtime siblings")
        original = sys.path[:]
        self.addCleanup(setattr, sys, "path", original)
        sys.path[:0] = [str(cli), str(runtime)]

    def test_prepare_command(self):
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

    def test_operator_examples_parse_without_running_handlers(self):
        from xian_cli.commands.localnet import register_localnet_commands
        from xian_cli.commands.operations import register_node_operations
        from xian_cli.commands.snapshots import register_snapshot_commands

        parser = argparse.ArgumentParser()
        groups = parser.add_subparsers(required=True)
        register_snapshot_commands(groups)
        register_node_operations(
            groups.add_parser("node").add_subparsers(required=True)
        )
        register_localnet_commands(
            groups.add_parser("network").add_subparsers(required=True)
        )
        replacements = {
            "$HEIGHT": "100",
            "$ARCHIVE_SHA256": "a" * 64,
            "$BLOCK_HASH": "b" * 64,
            "$APP_HASH": "c" * 64,
        }
        seen = set()
        guide = (ROOT / "xian-node-skill/SKILL.md").read_text()
        for line in guide.replace("\\\n", " ").splitlines():
            line = line.removeprefix("uv run --project xian-cli ")
            if not line.startswith(("xian node ", "xian network ", "xian snapshot ")):
                continue
            if line.startswith("xian node malachite "):
                continue  # Covered by the peer enrollment test.
            with self.subTest(command=line):
                args = [
                    replacements.get(arg, arg)
                    for arg in shlex.split(line.partition(" > ")[0])[1:]
                ]
                parser.parse_args(args)
                seen.add(args[2] if args[0] == "network" else args[1])
        self.assertTrue(
            {
                "init",
                "start",
                "status",
                "logs",
                "health",
                "peers",
                "storage",
                "inspect",
                "prune",
                "verify",
            }
            <= seen,
            seen,
        )
