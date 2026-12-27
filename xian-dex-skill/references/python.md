# Direct Python integration

Use only the section for the requested operation. The snippets share an
open `Xian` client named `xian` bound to the reviewed trader `wallet` and
the verified local chain. Use `with Xian(rpc, wallet=wallet) as xian:` and
check `xian.chain_id` before any write. Replace sample pairs, amounts,
tolerances and deadlines with reviewed values. Each write needs a confirmed
successful receipt before another can depend on it.

## Setup

Use sibling `xian-py` and `xian-contracting` source checkouts for the V2
examples. Run from their parent directory. [Pinned SDK setup](https://github.com/xian-technology/xian-docs-web/blob/main/tools/xian-py.md#install)

```bash
uv sync --project xian-py --frozen
uv run --project xian-py --no-sync python your_dex_script.py
```

```python
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, localcontext
from xian_py import Xian, to_contract_time

def deadline(minutes: int = 5) -> dict:
    timestamp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return to_contract_time(timestamp)

def price_bound(quote, places, bps, *, maximum=False):
    if type(places) is not int or not 0 <= places <= 30:
        raise ValueError("Invalid token precision")
    if type(bps) is not int or not 0 <= bps < 10000:
        raise ValueError("Invalid slippage")
    with localcontext() as ctx:
        ctx.prec = 100
        unit = Decimal(1).scaleb(-places)
        factor = 10000 + bps if maximum else 10000 - bps
        value = Decimal(str(quote)) * factor / 10000
        result = value.quantize(unit, rounding=ROUND_CEILING if maximum else ROUND_FLOOR)
    if result <= 0:
        raise ValueError("Bound below one token unit")
    return int(result) if places == 0 else result

def require_success(tx):
    if tx.receipt is None or not tx.receipt.success:
        raise RuntimeError(tx.tx_hash, tx.admission, tx.message)
    return tx.receipt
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

## Approval and settlement

Determine settlement precision from the token's `get_metadata()` export.
If the export or precision is absent the router uses the full 30 places.
Cap larger declared precision at 30. A watched asset's display decimals
can differ. The examples below use 100 basis points and the native
`currency` grid (30 places). Confirm that tolerance with the user.

Inspect the spender's existing allowance. If an approval is required,
review and confirm the exact amount before sending the trade. For a
helper buy approve `max_input` of the sell token, for a helper sell approve
`amount` of that token. For a router swap approve `amountIn` to `con_dex`.
Recheck the quote after approval. Reconcile any remaining allowance and
obtain authorization before changing it.

```python
def approve_amount(xian, token, spender, amount):
    tx = xian.approve(contract=spender, token=token, amount=amount, mode="commit")
    return require_success(tx)
```

## Single-pair helper

### Buy a gross amount

```python
max_input = price_bound(input_needed, 30, 100, maximum=True)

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
receipt = require_success(tx)
```

### Sell

```python
quoted = xian.call("con_dex", "getAmountsOut", {
    "amountIn": 25,
    "src": "con_my_token",
    "path": [pair_id],
})
min_out = price_bound(quoted[-1], 30, 100)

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
receipt = require_success(tx)
```

`getAmountsOut` applies the fee tier of the simulated signer, which `xian.call`
takes from the client's wallet. Quote with the same wallet that signs the
trade.

## Direct Router Swaps

### Single Pair with Fee-On-Transfer Support

Supply a reviewed positive `net_minimum` in destination units. A reserve
quote alone cannot predict a token’s transfer tax.

```python
tx = xian.send_tx(
    contract="con_dex",
    function="swapExactTokenForTokenSupportingFeeOnTransferTokens",
    kwargs={
        "amountIn": 100,
        "amountOutMin": net_minimum,
        "pair": pair_id,
        "src": "currency",
        "to": wallet.public_key,
        "deadline": deadline(5),
    },
    mode="commit",
)
receipt = require_success(tx)
```

### Multi-Hop

Resolve the destination token's precision from its `get_metadata()` export.
Use 30 when it has no declared precision and cap larger values at 30. This
example assumes the destination specifies six places and the user allows
1% slippage. The displayed minimum and the submitted `amountOutMin` match.

```python
path = [pair_a, pair_b]

quoted = xian.call("con_dex", "getAmountsOut", {
    "amountIn": 100,
    "src": "currency",
    "path": path,
})

min_out = price_bound(quoted[-1], 6, 100)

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
receipt = require_success(tx)
```

## Liquidity

### Add Liquidity

Approve both underlying tokens to `con_dex` first, then add liquidity. The pair
must have a registered bound LP token; bootstrap/operator code usually calls
`con_pairs.registerLpToken(...)` before pair creation. It accepts only an unchanged
`con_lp_token` with `minter_address="con_pairs"` and no contract owner. Only pass the optional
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
receipt = require_success(tx)
```

### Remove Liquidity

LP balances and LP allowances live in the bound LP token contract, not in
`con_pairs`. Resolve the LP token, approve it to `con_dex`, then remove
liquidity.

```python
lp_token = xian.call("con_pairs", "lpTokenFor", {"pair": pair_id})

approve_amount(xian, lp_token, "con_dex", 10)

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
receipt = require_success(tx)
```
