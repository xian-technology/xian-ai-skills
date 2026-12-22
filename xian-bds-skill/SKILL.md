---
name: xian-bds
description: Query or recover Xian BDS indexed history and PostGraphile GraphQL. Use for index lag, event replay, token inventory, DEX candles, missing history, snapshots and reindexing.
---

# Xian BDS Skill

## Choose a Read Surface

When enabled, BDS indexes finalized blocks in PostgreSQL for history, event
replay, token inventory, DEX candles, and developer rewards.
Indexed ABCI routes require BDS on the queried node. PostGraphile is an
optional, read-only GraphQL API over that index. Consensus, transaction
submission and native pool verification work without either service. For
private XIAN recovery scan the committed pool ledger on the validating node.

1. Use Malachite RPC for node status. Read current state and contract values
   directly via ABCI. The index follows the chain with a delay. Changes the
   chain makes itself have `origin_type` `system` and hash `SYSTEM_<height>`.
2. For indexed ABCI, call `get_bds_status()` (`/bds_status`) on the target RPC.
   A node with BDS disabled can return `Unknown query path: bds_status`.
   Check the follower, database and verified index independently of node
   readiness. For a strict CLI check use
   `xian node health --node-url "$RPC" --expect-chain-id "$CHAIN_ID" --require-bds`.
   Inspect `issues` and `bds` in the report. An unavailable index fails this
   check, while ordinary node health can pass. For read-after-write, require
   coverage of the transaction's finalized height.
3. Check the GraphQL endpoint independently from the caller's network with a
   small query against the required schema. A BDS health response alone does
   not establish GraphQL reachability. If you use a separate indexed endpoint,
   confirm it serves the same chain.

## Triage stale or empty results

| Observation | Next check |
| --- | --- |
| `index_ready` false or absent | Verification is incomplete or unknown even if lag is zero. Check the follower's history and checkpoint. |
| `worker_running` false or `db_status` other than `ok` | Check the follower and PostgreSQL independently. |
| Missing `indexed_height` or `height_lag` | Coverage is unknown. Inspect alerts and database status. |
| Positive lag | Compare successive heights and writer status. Bound the wait and report the last covered height. |
| `indexed_height_ahead` | Lag can be zero. Verify database, genesis and RPC identity before consuming results. |
| `index_history_gap` | A historical block is missing. Plan a verified restore or a rebuild with complete blocks and receipts. |
| `db_unavailable` or `indexing_failed` | Check PostgreSQL and writer logs before changing the index. |

Treat an empty page as evidence only for data covered by a healthy index. A timeout, an ABCI
error, or a GraphQL `errors` response provides no evidence that a record is
absent. An archival RPC source can support index recovery when it retains the
missing block range.

## Preferred Client Surface

Use matching current `xian-py` and node builds. The follower reads committed
history. Monitor `spool_pending_count` and `spool_total_bytes` when diagnosing
the spool. A legacy `queue_depth` value cannot establish progress.

For a current read, use the same private RPC for both observations. This
guard mirrors the CLI's strict index requirements. An older client or node
missing the verification fields needs an upgrade before it can pass.

```python
def require_current_index(status, observed_height):
    tip = status.current_block_height
    if not (
        status.worker_running is True
        and getattr(status, "index_ready", None) is True
        and getattr(status, "db_status", None) == "ok"
        and status.alerts == []
        and status.height_lag == 0
        and type(observed_height) is int
        and type(tip) is int
        and status.indexed_height == tip >= observed_height > 0
    ):
        raise RuntimeError("Index freshness unconfirmed", status.indexed_height)
```

With the function above defined, replace the example RPC and addresses
with those of the selected indexed replica and accounts.

```python
from xian_py import Xian

with Xian("http://127.0.0.1:37000") as xian:
    node = xian.get_node_status()
    if node.catching_up is not False:
        raise RuntimeError("Node sync unconfirmed")
    require_current_index(xian.get_bds_status(), node.latest_block_height)
    blocks = xian.list_blocks(limit=20)
    txs = xian.list_txs_by_sender("sender_key", limit=50)
    events = xian.list_events("con_pairs", "Swap", limit=25)
    history = xian.get_state_history("currency.balances:alice", limit=25)
    token_contracts = xian.get_token_contracts(limit=20)
    token_balances = xian.get_token_balances("owner_key", include_zero=False)
```

The current Python client decodes V2 contract data recursively, including
exact decimals and wide integers. A numeric-looking string stored by the
contract remains text. Keep amounts exact when exporting indexed records.
In raw BDS rows and GraphQL JSON columns (event `data`, state values) a decimal
is `{"__fixed__": "1.5"}` and an integer outside the safe JavaScript range is
`{"__big_int__": "..."}`. MCP tools render decimal amounts as strings and wide
integers with `__big_int__`. BDS operator measurements can include fractional
timings.

## Resume a consumer

```python
def replay_page(xian, cursor, commit_event):
    events = xian.list_events("con_pairs", "Swap", after_id=cursor, limit=100)
    for event in events:
        if event.id is None or event.id <= cursor:
            raise ValueError("Missing or non-increasing event ID")
        commit_event(event, event.id)
        cursor = event.id
    return cursor
```

Start at zero for ascending replay. Make `commit_event` persist the effect
and cursor together, or use an idempotent sink. Keep a cursor per index
and filter. IDs can have gaps. On an empty page leave the cursor unchanged.
For a rebuilt index, compare a shared finalized block hash and locate the
checkpoint transaction and event position. Resume with its new ID or replay
from an earlier verified point and deduplicate. A transaction can emit more
than one event.

For filtered replay on a current node use
`page = xian.event_page("con_pairs", "Swap", filters=fields, after_id=cursor)`.
Process `page.items` and persist `page.scanned_id` after the effects are durable.
A page with no matches can still advance this cursor. Continue scanning while
`page.full` is true. Keep the same filters and index. Unsupported nodes raise
an error instead of silently widening this query.

The SDK tries indexed ABCI first and can fall back to GraphQL for
`list_events` and `get_events_for_tx`. When using MCP `dex_list_events` across multiple
event sources, commit the returned cursor only when `complete` is true.

## Optional PostGraphile Endpoint

Get the GraphQL URL from the operator of the indexed database. A default
localnet provides RPC only. The `xian-deploy` [indexer profile](https://github.com/xian-technology/xian-deploy/blob/main/roles/xian_malachite/PROFILES.md#dedicated-indexer)
provisions a BDS replica with PostgreSQL 18. It can also run the separately
pinned PostGraphile image. Check the proxy's `/readyz` and a bounded query.
Keep the database private.

The optional Stack PostGraphile service uses `http://127.0.0.1:5000/graphql`
when configured locally. `/graphiql` is its browser UI.

Set `XIAN_GRAPHQL` for the MCP server or pass the query URL to the Python SDK:

```python
from xian_py import Xian, XianClientConfig

config = XianClientConfig(graphql_url="http://127.0.0.1:5000/graphql")
with Xian("http://127.0.0.1:37000", config=config) as xian:
    market = xian.get_dex_market_history("currency", "con_example_token", first=25)
```

For direct GraphQL, inspect the served schema. PostGraphile v5 uses `id` for
global IDs and `rowId` for numeric table IDs such as event cursors. Send
`BigInt` variables as strings. Use bounded connections, for example
`{ allBlocks(first: 1) { nodes { height } } }`. Public query mode requires
`first` or `last` on connections and limits offset, depth, and operation
cost. See `xian-docs-web/api/graphql.md` for query examples and
`xian-ai-guides/bds_graphql_schema.json` for the published schema snapshot.

## DEX Market History

Resolve a token pair in either order with `get_dex_market_history` in Python
or `dex_market_history` in MCP. Both use GraphQL. In Python pass `next_after`
as `after` for older fills and `candles.next_before` as `candle_before` for
older candles. The two cursors are independent. Each fill has a numeric event
ID and transaction hash. Amounts are exact decimals, and candle prices are
token1 per token0. Use current contract reads for live quotes.

If you already have a pair ID, `get_dex_candle_page(market_id=pair_id)` uses
indexed ABCI and works without GraphQL. Pass `next_before` as `end` for older
pages, keeping the pair, interval, and any `start` fixed with zero offset.
Continue until the cursor is null, even when a page is shorter than the limit.

## Index Recovery

For diagnosis stop before import or reset. Obtain authorization for the
specific replacement and preserve a rollback copy. Never clear a legacy
spool until its coverage is verified.

Match the database, spool, snapshot, and RPC backfill source to the target
chain and its execution policy. Pruned RPC history cannot fill missing block
ranges. Use a compatible snapshot or a source with the required history.

Run the snapshot commands from `xian-abci` and pass the native application
home, which contains `config/xian.toml`, `config/genesis.json`, and `xian/`.
Set `[bds].rpc_url` when the trusted node RPC uses a custom address. Import
replaces the target BDS schema. Rehearse in an isolated instance and stop the
target BDS writer before importing. Keep PostgreSQL and the trusted RPC source
available for the restore.

```bash
uv run xian-bds-snapshot --home "$NODE_HOME/app" export --output-path ./bds-snapshot.tar.gz
```

For an approved restore use a verified input archive. By default the local
node must retain the finalized block and application hash for its checkpoint.
If that height was pruned, use `--expected-sha256` with an independently
trusted publisher digest. Hashing the download itself cannot establish trust.

```bash
uv run xian-bds-snapshot --home "$NODE_HOME/app" import --input-path ./bds-snapshot.tar.gz
```

A full rebuild uses `uv run xian-bds-reindex --home "$NODE_HOME/app" --reset`
from the genesis initial height with the writer stopped. For pruned history
use `--trusted-archive-rpc-url` with an approved archive sharing a finalized
checkpoint. A supplied `--start-height` must be the next required height.

After restoring, resume the writer, verify contiguous history, compare a
known transaction and check that indexed height follows new commits.
The archive restores indexed PostgreSQL data. Full node recovery needs the
native certified snapshot or replay procedure. See the [node snapshot and
pruning guide](https://github.com/xian-technology/xian-abci/blob/main/docs/SNAPSHOTS_AND_PRUNING.md#bds-snapshots).

## Validation

Exercise the same indexed read against a caught-up index, during lag, and
with the required service unavailable. Check that basic RPC tasks still work
with BDS disabled. For GraphQL, check the actual query and its pagination
against the target schema. For cross-repo BDS and snapshot behavior, use the
`xian-stack` localnet harness:

```bash
make localnet-e2e
```
