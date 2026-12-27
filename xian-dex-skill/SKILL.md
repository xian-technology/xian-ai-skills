---
name: xian-dex
description: Quote and plan Xian DEX swaps and liquidity, integrate con_pairs, con_dex and con_dex_helper, troubleshoot approvals and recover DEX events via MCP or Python.
---

# Xian DEX

## Choose the operation

A quote or plan needs no spending authority. Stop there unless execution
is authorized for the exact route, amounts, recipient and limits. Match
the target deployment to its [DEX interface and bundle](https://github.com/xian-technology/xian-dex/blob/main/dex-interface.json)
before generating calls. Use the same signer for quoting and trading because
the fee tier depends on it. Work from live reserves, never indexed candles.
Every trade and liquidity call needs a short absolute future deadline.

| Goal | Contract or tool | Bound and spender |
| --- | --- | --- |
| Discover or quote | `con_pairs` and `con_dex`, or MCP discovery and quotes | No approval |
| Buy a target gross amount on one pair | `con_dex_helper.buy` | Cap input with `max_input`. Approve the helper. |
| Sell an exact amount on one pair | `con_dex_helper.sell` | Require positive recipient `min_out`. Approve the helper. |
| Route through several pairs | `con_dex` | Require `amountOutMin` and a short absolute deadline. Approve the router. |
| Add or remove liquidity | `con_dex` | Enforce both token minima. Approve both inputs for adding or the bound LP token for removing. |

A helper buy checks the pool’s gross output. Transfer fees can reduce the
recipient’s credit. For a required net minimum, choose a path enforcing it
at the recipient or decline to promise that fill. A helper buy pulls only
the calculated input, which can leave an allowance.

For direct contract calls, see [Python quotes and execution](references/python.md).
Use [event replay](#events) for monitoring and reconciliation.

## Agent Tool Workflow

Prefer the dedicated `xian-mcp-server` tools when available. Check the
served tool schemas and the deployed bundle together.
Supply MCP amount fields as decimal text, for example `"1.000000000000000001"`.
Slippage on MCP plans is an integer number of basis points. Generic MCP
contract kwargs use canonical `__fixed__` or `__big_int__` wrappers.

- discovery: `dex_list_pairs`, `dex_get_pair`
- quotes: `dex_quote_exact_in`, `dex_quote_exact_out`
- server-issued plans: `dex_plan_swap`, `dex_plan_add_liquidity`,
  `dex_plan_remove_liquidity`
- gated submission: `dex_submit_swap`, `dex_submit_add_liquidity`,
  `dex_submit_remove_liquidity`
- low-latency live wait without BDS: `dex_wait_live_event`
- indexed verification/recovery: `dex_list_events`

Plans are structured audit JSON with the route and hop amounts, exact approval
and router calls, signer fee tier, slippage minimums, an absolute deadline,
fee-on-transfer selection, price impact, warnings, an opaque `plan_id`, a
canonical SHA-256 digest, and issue/expiry timestamps. Show the full plan to the
user before submission. Include the signer, recipient, actual spender and
deadline. With a trusted local server configured for an encrypted active
backup, pass `private_key=""`, the matching `plan_id` and every field of the
plan's `confirm` object to the submit tool: the recipient, the tokens, what is
spent and the least that comes back. If one differs from the plan, nothing is
signed and the plan is used up; make a fresh one. A slippage of 100 percent is
refused.
Keep credentials in the owner's signer. Never ask for a seed in chat, send
a key to a remote tool or enable unsafe-wallet tools for a quote. If local
signing is unavailable, return the plan for the owner's approval workflow.

The registry is bounded and process-local. Submission claims a plan once
before wallet validation or network work. Expiry, eviction or restart can
invalidate a plan. On an error, inspect any returned `transactions` in order.
Confirm each receipt or reconcile its hash. Check live allowances, balances
and fills before issuing a replacement. A committed approval survives a
failed swap. Requote and obtain approval for a changed plan. Never replay a
multi-call sequence while its outcome is uncertain.

The router has no exact-output transaction function. Exact-output quoting is
supported, while an exact-output swap plan becomes an exact-input call whose
input is capped by slippage and whose `amountOutMin` is the requested output.
Fee-on-transfer exact-output plans are rejected because they cannot guarantee
the received amount. The exact-input router spends that full input cap; unused
slippage headroom becomes additional output rather than a refund.

## Events

Key indexed DEX events are on `con_pairs`:

- `PairCreated`
- `Mint`
- `Burn`
- `Swap`
- `Sync`
- `LpTokenRegistered`

LP token `Transfer`, `Approve`, `Mint`, and `Burn` events are on the bound LP
token contracts. Router admin events such as `ZeroFeeTraderUpdated` are on
`con_dex`.

```python
swaps = xian.list_events("con_pairs", "Swap", limit=50)
pair_created = xian.list_events("con_pairs", "PairCreated", limit=25)
router_events = xian.list_events("con_dex", "ZeroFeeTraderUpdated", limit=25)
```

For Python consumers on a current indexed node,
`xian.event_page("con_pairs", "Swap", after_id=cursor, filters=fields)`
returns `items`, `scanned_id` and `full`. Persist `scanned_id` after processing
the page, including empty filtered pages. Continue while `full` is true.
Check the BDS follower's verified height before treating a gap as inactivity.

Without a cursor the MCP list is newest first. For durable replay start with
`after_id=0` or the last committed BDS event ID. Process in ascending order.
Commit `next_after_id` only after all effects are durable and `complete` is
true. Retry partial reads from the old cursor and deduplicate by index and
event ID. When switching or rebuilding an index, compare a known finalized
block hash and match a checkpoint event by transaction hash and event index
when available. Resume with its ID on the new index. If a match cannot be
established, replay an overlapping range or restart at zero and reconcile
against committed receipts before enabling trades.

For a bounded low-latency wait, `dex_wait_live_event(contract, event, ...)`
subscribes to finalized transaction events through Malachite RPC without
BDS. Start the wait before the transaction or external activity you expect to
observe. It is intentionally non-durable: disconnects, process restarts, and
events finalized before subscription can be missed, and it returns no replay
cursor. Recover with `dex_list_events(after_id=...)` when BDS is available.

## Common Failure Cases

Router and pair assertions use `SNAKX:*` messages. Expect errors such as:

- `SNAKX: EXPIRED`
- `SNAKX: INVALID_PATH`
- `SNAKX: NO_PAIR`
- `SNAKX: INSUFFICIENT_OUTPUT_AMOUNT`
- `SNAKX: INSUFFICIENT_LIQUIDITY`

`con_dex_helper` checks its own inputs first, with plain messages such as
`Trade deadline has expired`, `Pair does not exist` and
`Required input ... exceeds max_input ...`.

Treat them as normal routing/market validation failures, not transport errors.

## Automation checks

Test a stale quote, expiry, a zero rounded minimum, an approval followed by a
failed swap, and a disconnect after broadcast. For each, reconcile receipts
and allowances before further action. Apply the user's trading limits to
every order. A replayed event must not produce a second trade.

## Resources

- [xian-tech-py on PyPI](https://pypi.org/project/xian-tech-py/)
- [xian-technology/xian-py](https://github.com/xian-technology/xian-py)
- [xian-technology/xian-dex](https://github.com/xian-technology/xian-dex)
- current DEX contracts:
  - `src/con_dex.py`
  - `src/con_dex_helper.py`
  - `src/con_pairs.py`
  - `src/con_lp_token.py`
