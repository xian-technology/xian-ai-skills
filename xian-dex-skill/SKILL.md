---
name: xian-dex
description: Build against the current Xian DEX contracts. Use when quoting, swapping, adding or removing liquidity, reading DEX events, or designing autonomous trading flows on Xian.
---

# Xian DEX Skill

Use this skill when working with the current Xian DEX contracts.

Default client stack:

- install package: `xian-tech-py`
- import module: `xian_py`

## Contract Map

Current DEX surface:

- `con_pairs`
  - pair registry
  - reserves
  - LP token registration and pair-to-LP-token binding
  - DEX events such as `PairCreated`, `LpTokenRegistered`, `Mint`, `Burn`,
    `Swap`, `Sync`

- `con_lp_token`
  - XSC001-compatible LP token template
  - LP balances, transfers, and approvals for bound pair positions

- `con_dex`
  - quote helpers
  - direct router swaps
  - liquidity add/remove
  - fee-on-transfer token support
  - zero-fee trader controls

- `con_dex_helper`
  - single-pair `buy(...)` and `sell(...)`
  - signed price bound (`max_input` for a buy, `min_out` for a sell) plus
    deadline wrapper for common user flows

## First Rule

Prefer:

- the first-class `dex_*` MCP/HTTP tools when `xian-mcp-server` is available
- `con_dex_helper.buy(...)` / `sell(...)` for simple single-pair trades
- direct `con_dex` calls for multi-hop routes and liquidity operations

That matches the current contract split.

The canonical generated-client input is `xian-dex/dex-interface.json`. Do not
infer exported signatures or safety policies from old examples when that
manifest is available.

## Agent Tool Workflow

`xian-mcp-server` exposes a safe plan-first workflow over both MCP stdio and its
shared HTTP catalog:

This tool contract requires `xian-mcp-server` version `0.1.1` or newer for V2 numbers.
Use the `xian-dex` `0.2.0` bundle and interface for a fresh V2 chain.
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
user before submission. After authorization, pass only `plan_id` and the private
key to the matching submit tool; never reconstruct or send calls to a submitter.

The server stores the canonical plan in a bounded process-local registry.
Submission atomically consumes it before wallet validation, simulation, or any
transaction, which prevents concurrent execution and replay after partial
multi-call failures. Plans expire quickly and do not survive a server restart;
if submission reports an unknown, expired, consumed, invalidated, or evicted
`plan_id`, create and confirm a fresh plan. Submission tools use the unsafe-wallet
gate and simulate by default.

The router has no exact-output transaction function. Exact-output quoting is
supported, while an exact-output swap plan becomes an exact-input call whose
input is capped by slippage and whose `amountOutMin` is the requested output.
Fee-on-transfer exact-output plans are rejected because they cannot guarantee
the received amount. The exact-input router spends that full input cap; unused
slippage headroom becomes additional output rather than a refund.

## Setup

Use sibling `xian-py` and `xian-contracting` source checkouts for the V2
examples. Run from their parent directory. [Pinned SDK setup](https://github.com/xian-technology/xian-docs-web/blob/main/tools/xian-py.md#install)

```bash
uv sync --project xian-py --frozen
uv run --project xian-py --no-sync python your_dex_script.py
```

```python
from datetime import datetime, timedelta, timezone
from xian_py import Xian, Wallet

wallet = Wallet("your_private_key")
xian = Xian("http://127.0.0.1:26657", wallet=wallet)

def deadline(minutes: int = 5) -> dict:
    timestamp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return {"__time__": [*timestamp.timetuple()[:6], timestamp.microsecond]}
```

The current helper and router contracts require an absolute future
`datetime.datetime` deadline. Do not use the older relative `deadline_min`
pattern.

## Pair Discovery

Pairs are keyed by canonical token ordering.

```python
def canonical_tokens(token_a: str, token_b: str) -> tuple[str, str]:
    return (token_a, token_b) if token_a < token_b else (token_b, token_a)

token0, token1 = canonical_tokens("currency", "con_my_token")
pair_id = xian.get_state("con_pairs", "toks_to_pair", token0, token1)

if pair_id is None:
    raise ValueError("pair does not exist")

reserve0, reserve1, _ = xian.call("con_pairs", "getReserves", {"pair": pair_id})
```

## Quotes

### Single-Pair Quote

```python
amounts = xian.call("con_dex", "getAmountsOut", {
    "amountIn": 100,
    "src": "currency",
    "path": [pair_id],
})

expected_out = amounts[-1]
```

### Input Needed for a Target Buy

The trade fee depends on the signer (zero-fee traders pay none), so pass the
trading account. `tokenIn`/`tokenOut` make the result respect each token's
precision grid; without them the full 30-digit grid is used.

```python
fee_bps = xian.call("con_dex", "getTradeFeeBps", {"account": wallet.public_key})
reserve_in, reserve_out = (reserve0, reserve1) if token0 == "currency" else (reserve1, reserve0)
input_needed = xian.call("con_dex", "getAmountIn", {
    "amountOut": 50,
    "reserveIn": reserve_in,
    "reserveOut": reserve_out,
    "feeBps": fee_bps,
    "tokenIn": "currency",
    "tokenOut": "con_my_token",
})
```

## Approvals

Which contract you approve depends on the path:

- helper flow: approve `con_dex_helper`
- direct router flow: approve `con_dex`

### Helper Approval

```python
xian.approve(
    contract="con_dex_helper",
    token="currency",
    amount=250,
    mode="commit",
)
```

### Direct Router Approval

```python
xian.approve(
    contract="con_dex",
    token="currency",
    amount=250,
    mode="commit",
)
```

## Single-Pair Buy / Sell with `con_dex_helper`

The helper trades one direct pair. The signer fixes the price bound at signing
time: `buy` takes `max_input` (the most of `sell_token` you will pay for exactly
`amount` of `buy_token`), `sell` takes `min_out` (the least `buy_token` you
accept for `amount` of `sell_token`). Both bounds must be positive; a reserve
change before execution can only make the trade revert. Derive the bound from a
fresh quote and the user's slippage tolerance, rounded against the user, and
approve the helper for at least the amount it pulls (`max_input` for a buy,
`amount` for a sell).

### Buy

```python
from decimal import Decimal, ROUND_CEILING, localcontext

# input_needed from the getAmountIn quote above, 1% slippage, 6-place sell token
with localcontext() as ctx:
    ctx.prec = 100  # V2 values can have 91 significant digits
    max_input = (Decimal(str(input_needed)) * Decimal("1.01")).quantize(
        Decimal("0.000001"), rounding=ROUND_CEILING
    )

tx = xian.send_tx(
    contract="con_dex_helper",
    function="buy",
    kwargs={
        "buy_token": "con_my_token",
        "sell_token": "currency",
        "amount": 50,
        "max_input": max_input,
        "deadline": deadline(5),
    },
    mode="commit",
)
```

### Sell

```python
from decimal import Decimal, ROUND_FLOOR, localcontext

quoted = xian.call("con_dex", "getAmountsOut", {
    "amountIn": 25,
    "src": "con_my_token",
    "path": [pair_id],
})
with localcontext() as ctx:
    ctx.prec = 100
    min_out = (Decimal(str(quoted[-1])) * Decimal("0.99")).quantize(
        Decimal("0.000001"), rounding=ROUND_FLOOR
    )

tx = xian.send_tx(
    contract="con_dex_helper",
    function="sell",
    kwargs={
        "sell_token": "con_my_token",
        "buy_token": "currency",
        "amount": 25,
        "min_out": min_out,
        "deadline": deadline(5),
    },
    mode="commit",
)
```

`getAmountsOut` applies the fee tier of the simulated signer, which `xian.call`
takes from the client's wallet. Quote with the same wallet that signs the
trade.

## Direct Router Swaps

### Single Pair with Fee-On-Transfer Support

```python
tx = xian.send_tx(
    contract="con_dex",
    function="swapExactTokenForTokenSupportingFeeOnTransferTokens",
    kwargs={
        "amountIn": 100,
        "amountOutMin": 90,
        "pair": pair_id,
        "src": "currency",
        "to": wallet.public_key,
        "deadline": deadline(5),
    },
    mode="commit",
)
```

### Multi-Hop

Resolve the destination token's precision from its `get_metadata()` export.
Use 30 when it has no declared precision and cap larger values at 30. This
example assumes the destination specifies six places and the user allows
1% slippage. The displayed minimum and the submitted `amountOutMin` match.

```python
from decimal import Decimal, ROUND_FLOOR, localcontext

path = [pair_a, pair_b]

quoted = xian.call("con_dex", "getAmountsOut", {
    "amountIn": 100,
    "src": "currency",
    "path": path,
})

output_precision = 6
with localcontext() as ctx:
    ctx.prec = 100  # 91-digit V2 coefficient and the slippage multiplication
    unit = Decimal(1).scaleb(-output_precision)
    min_out = (Decimal(str(quoted[-1])) * Decimal("0.99")).quantize(unit, rounding=ROUND_FLOOR)
if min_out == 0:
    raise ValueError("minimum output is below one destination token unit")

tx = xian.send_tx(
    contract="con_dex",
    function="swapExactTokensForTokens",
    kwargs={
        "amountIn": 100,
        "amountOutMin": min_out,
        "path": path,
        "src": "currency",
        "to": wallet.public_key,
        "deadline": deadline(5),
    },
    mode="commit",
)
```

## Liquidity

### Add Liquidity

Approve both underlying tokens to `con_dex` first, then add liquidity. The pair
must have a registered bound LP token; bootstrap/operator code usually calls
`con_pairs.registerLpToken(...)` before pair creation. Only pass the optional
`lpToken` argument to `addLiquidity(...)` when it matches the registered token.

```python
tx = xian.send_tx(
    contract="con_dex",
    function="addLiquidity",
    kwargs={
        "tokenA": "currency",
        "tokenB": "con_my_token",
        "amountADesired": 1000,
        "amountBDesired": 500,
        "amountAMin": 990,
        "amountBMin": 495,
        "to": wallet.public_key,
        "deadline": deadline(10),
    },
    mode="commit",
)
```

### Remove Liquidity

LP balances and LP allowances live in the bound LP token contract, not in
`con_pairs`. Resolve the LP token, approve it to `con_dex`, then remove
liquidity.

```python
lp_token = xian.call("con_pairs", "lpTokenFor", {"pair": pair_id})

xian.approve(
    contract="con_dex",
    token=lp_token,
    amount=10,
    mode="commit",
)

tx = xian.send_tx(
    contract="con_dex",
    function="removeLiquidity",
    kwargs={
        "tokenA": "currency",
        "tokenB": "con_my_token",
        "liquidity": 10,
        "amountAMin": 9,
        "amountBMin": 4,
        "to": wallet.public_key,
        "deadline": deadline(10),
    },
    mode="commit",
)
```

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

For restart-safe consumers, store the last processed event's `id` (the SDK's
`IndexedEvent.id`, the BDS event id) and pass it as `after_id=...` on the next
poll. MCP `dex_list_events` returns the same cursor as `next_after_id`.

For a bounded low-latency wait, `dex_wait_live_event(contract, event, ...)`
subscribes directly to finalized transaction events on Malachite's Comet-compatible RPC and does not need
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

## Autonomous Agent Pattern

The clean autonomous posture is a hybrid live-plus-recovery loop:

1. persist the last processed BDS event `id` when durable recovery is required
2. use `dex_wait_live_event` for immediate finalized notifications
3. calculate the trade off-chain
4. approve and execute the trade
5. verify the confirmed tx receipt
6. reconcile with `dex_list_events(after_id=...)` after reconnect/startup
7. only then trigger side effects such as notifications or social posts

With `xian-mcp-server`, use these building blocks:

- `dex_list_events`
- `dex_wait_live_event`
- `dex_quote_exact_in` / `dex_quote_exact_out`
- `dex_plan_swap`
- `dex_submit_swap(private_key, plan_id)` after explicit authorization

The live event surface is a bounded WebSocket wait, not a durable queue. The
indexed event surface remains cursor-based polling. Persist `next_after_id` for
recovery and never assume a live timeout proves that no matching event was
finalized.

## Safety Rules

- Always set a short explicit deadline.
- Always quote before trading.
- Always use `amountOutMin` / slippage bounds.
- Prefer a dedicated trading wallet with capped approvals.
- Prefer helper flows for simple single-pair trades.
- Re-check the confirmed receipt before treating a trade as successful.
- Use direct node WebSocket events for speed and BDS/indexed reads for recovery;
  do not scrape the dashboard.
- Use uv-managed Python commands for SDK-based bots and deployment scripts.

## Resources

- [xian-tech-py on PyPI](https://pypi.org/project/xian-tech-py/)
- [xian-technology/xian-py](https://github.com/xian-technology/xian-py)
- [xian-technology/xian-dex](https://github.com/xian-technology/xian-dex)
- current DEX contracts:
  - `src/con_dex.py`
  - `src/con_dex_helper.py`
  - `src/con_pairs.py`
  - `src/con_lp_token.py`
