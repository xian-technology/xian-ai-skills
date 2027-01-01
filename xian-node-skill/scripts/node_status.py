#!/usr/bin/env python3
"""Check Xian node sync status and display progress."""

import argparse
import json
import sys
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import urlopen


def get_status(rpc_url: str) -> dict:
    """Fetch node status from RPC endpoint."""
    try:
        with urlopen(f"{rpc_url.rstrip('/')}/status", timeout=5) as resp:
            reply = json.load(resp)
        status = reply.get("result") if isinstance(reply, dict) else None
        if not isinstance(status, dict):
            raise ValueError("RPC response has no status object")
        return status
    except (OSError, HTTPException, ValueError) as error:
        print(f"Could not read node status from {rpc_url}: {error}", file=sys.stderr)
        raise SystemExit(1) from None


def counter(value: object) -> int:
    """Accept only native nonnegative integer counters and their RPC strings."""
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        return int(value)
    raise ValueError("Invalid RPC counter")


def probe(rpc_url: str, endpoint: str, minimum_height: int = 1) -> str:
    """A missing probe must not hide a successful status read."""
    try:
        with urlopen(f"{rpc_url.rstrip('/')}/{endpoint}", timeout=5) as response:
            result = json.load(response)["result"]
        if endpoint == "ready":
            return "Yes" if counter(result["height"]) >= minimum_height else "No"
        return str(counter(result["n_peers"]))
    except HTTPError as error:
        error.close()
        if endpoint == "ready" and error.code == 503:
            return "No"
    except (OSError, HTTPException, KeyError, TypeError, ValueError):
        pass
    return "Unknown"


def flag(value: object, yes: str, no: str, unknown: str = "unknown") -> str:
    if value is True:
        return yes
    return no if value is False else unknown


def signing_summary(signing: dict) -> str:
    mode = signing.get("mode", "Unknown")
    if mode == "replica":
        return mode
    expected = flag(signing.get("expected"), "expected", "inactive")
    session = flag(signing.get("session_up"), "up", "down")
    return (
        f"{mode} ({expected}, session {session}), "
        f"prevote {signing.get('last_prevote_height', '?')}, "
        f"precommit {signing.get('last_precommit_height', '?')}, "
        f"failures {signing.get('failures_total', '?')}"
    )


def main():
    parser = argparse.ArgumentParser(description="Check Xian node status")
    parser.add_argument(
        "--rpc",
        default="http://localhost:26657",
        help="RPC endpoint (default: http://localhost:26657)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output raw JSON",
    )
    args = parser.parse_args()

    status = get_status(args.rpc)

    if args.json:
        print(json.dumps(status, indent=2))
        return

    node = status.get("node_info") or {}
    sync = status.get("sync_info") or {}
    try:
        current = counter(sync["latest_block_height"])
        identity = f"{node['moniker']} ({node['id'][:8]}...)"
        network = node["network"]
    except (KeyError, TypeError, ValueError):
        parser.exit(1, "Could not read node identity or height from /status\n")

    print(f"Node:     {identity}")
    print(f"Network:  {network}")
    print(f"Version:  {node.get('version', 'Unknown')}")
    print(f"Height:   {current:,}")
    print(f"Time:     {sync.get('latest_block_time') or 'Unknown'}")
    syncing = flag(sync.get("catching_up"), "Yes", "No", "Unknown")
    print(f"Syncing:  {syncing}")
    print(f"Ready:    {probe(args.rpc, 'ready', max(current, 1))}")
    print(f"Peers:    {probe(args.rpc, 'net_info')}")
    signing = status.get("signing")
    if isinstance(signing, dict):
        print(f"Signing:  {signing_summary(signing)}")


if __name__ == "__main__":
    main()
