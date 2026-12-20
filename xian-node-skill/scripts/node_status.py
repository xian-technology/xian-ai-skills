#!/usr/bin/env python3
"""Check Xian node sync status and display progress."""

import argparse
import json
import sys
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
    except (OSError, ValueError) as error:
        print(f"Could not read node status from {rpc_url}: {error}", file=sys.stderr)
        raise SystemExit(1) from None


def probe(rpc_url: str, endpoint: str) -> str:
    """A missing probe must not hide a successful status read."""
    try:
        with urlopen(f"{rpc_url.rstrip('/')}/{endpoint}", timeout=5) as response:
            result = json.load(response)["result"]
        if endpoint == "ready":
            return "Yes" if int(result["height"]) >= 0 else "Unknown"
        return str(int(result["n_peers"]))
    except HTTPError as error:
        error.close()
        if endpoint == "ready" and error.code == 503:
            return "No"
    except (OSError, KeyError, TypeError, ValueError):
        pass
    return "Unknown"


def signing_summary(signing: dict) -> str:
    mode = signing.get("mode", "Unknown")
    if mode == "replica":
        return mode
    expected = {True: "expected", False: "inactive"}.get(
        signing.get("expected"), "unknown"
    )
    session = {True: "up", False: "down"}.get(signing.get("session_up"), "unknown")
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
        current = int(sync["latest_block_height"])
        identity = f"{node['moniker']} ({node['id'][:8]}...)"
        network = node["network"]
    except (KeyError, TypeError, ValueError):
        parser.exit(1, "Could not read node identity or height from /status\n")

    print(f"Node:     {identity}")
    print(f"Network:  {network}")
    print(f"Version:  {node.get('version', 'Unknown')}")
    print(f"Height:   {current:,}")
    print(f"Time:     {sync.get('latest_block_time') or 'Unknown'}")
    syncing = {True: "Yes", False: "No"}.get(sync.get("catching_up"), "Unknown")
    print(f"Syncing:  {syncing}")
    print(f"Ready:    {probe(args.rpc, 'ready')}")
    print(f"Peers:    {probe(args.rpc, 'net_info')}")
    signing = status.get("signing")
    if isinstance(signing, dict):
        print(f"Signing:  {signing_summary(signing)}")


if __name__ == "__main__":
    main()
