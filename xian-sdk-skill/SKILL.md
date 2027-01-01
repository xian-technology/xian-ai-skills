---
name: xian-sdk
description: Build and debug Python integrations with xian-tech-py (xian_py). Use for sync or async clients, contract reads, simulations, chi estimates, signing, source deployment, receipts and indexed data.
---

# Xian Python SDK

Use `Xian` for synchronous code and `XianAsync` inside an event loop. Reuse
the client within a context manager. For terminal approval workflows use
`xian-wallet`. For contract logic see [contract examples](references/contract-patterns.md).

## Installation

The V2 examples use the source SDK. Check out the matching `xian-contracting`
and `xian-py` revisions as sibling directories. From their parent directory
run the following commands. The profile check prints `xian_vm_v2`.
[Pinned SDK setup](https://github.com/xian-technology/xian-docs-web/blob/main/tools/xian-py.md#install)

```bash
uv sync --project xian-py --frozen
uv run --project xian-py --no-sync python -c 'from xian_py import XianClientConfig; print(XianClientConfig().vm_profile)'
```

Add `--extra hybrid` for hybrid signing, `--extra hd` for mnemonic wallets, `--extra eth` for Ethereum wallet
compatibility, `--extra app` for application helpers or `--extra compile`
for offline compiler inspection to the sync command as needed. Execute your
script with `uv run --project xian-py --no-sync python your_script.py`.

## Integrate a Hub package

For reusable contracts, inspect `hub_get_release` or the Xian Hub catalog.
Pin the package version and manifest hash. For a bundle, verify its files
with the `xian-hub` skill and run `xian contract bundle validate contract-bundle.json`
from the extracted directory. Respect member order, optional roles and platform
dependencies. Before calling an existing deployment, compare its source on
the selected chain with the pinned member. A listing alone gives no evidence
that the contract is deployed there.

## Read without signing

Use the operator’s RPC or the URL reported by localnet status. A fresh
four-validator CLI localnet normally starts at the loopback address below.
Public reads need no funded key. Supply the actual address to inspect.
The SDK defaults to `xian_vm_v2`. Select a V1 profile only for an archived
fixture. The chain’s genesis controls execution.

```python
from xian_py import Xian

def inspect_account(address, rpc="http://127.0.0.1:37000"):
    with Xian(rpc) as xian:
        status = xian.get_node_status()
        balance = xian.token().balance_of(address)
        return status.network, status.latest_block_height, balance
```

On a current build, `status.version`, `status.signing` and
`status.validator_info` describe the native node and its local signing role.
Treat missing `catching_up` as unknown. Check `/ready` separately and
verify the expected chain ID before relying on the endpoint.

- `xian.get_state("currency", "approvals", owner, spender)` reads a composite
  key. `xian.state_key("currency", "balances", address).get()` reads one key.
- `xian.call("currency", "balance_of", {"address": address})` simulates an
  export and returns its result. `simulate` returns the full simulation.
  Caller-sensitive reads use the client wallet’s identity. Without a wallet,
  the SDK uses a fresh identity, which can change fees or permission checks.
- For repeated calls, bind `token = xian.contract("currency")` and use
  `token.call("balance_of", address=address)`. Pass an explicit `kwargs`
  dictionary for export arguments that collide with SDK options.
- Use `get_contract_source(name)` for the submitted source and
  `get_contract_ir(name)` for the compiled representation.

## Choose a signer for writes

Confirm the chain ID and sender independently. On a strict account-policy
v2 network use `AccountWallet` from `xian_py.account` (extras `hybrid` and `hd`).
`AccountWallet.from_mnemonic(phrase, account_index=n)` gives the address offline
and for free. It can receive at once. There is nothing to register: the first
transaction carries the public keys and costs the same as any other. The client
adds them by itself. Until then `_accounts.records` has no entry for the address,
which is no reason to refuse it. Handle `AccountError` by its `code`.

A service can use
`xian_py.signers.load_signing_wallet` with `active_backup_file`,
`backup_password`, `expected_address` and `chain_id` provided by its trusted
local configuration. Keep master and recovery credentials offline. Verify
the committed record after a rotation. Do not retry an admission
failure with another credential format.
[Accounts](https://github.com/xian-technology/xian-py/blob/main/docs/GUIDE.md#accounts)

On a compatible classical network, `Wallet()` creates an unfunded account.
`Wallet.from_mnemonic(phrase, account_index=n)` and
`HDWallet(phrase).get_wallet(account_index=n)` from `xian_py.wallet` share
browser and mobile indexed derivation. Preserve the integer index (default 0,
maximum 4294967295). Never print a mnemonic or embed private keys in source.

## Amounts at the API boundary

- For generic contract kwargs, use Python `int` or `Decimal(text)`. Python
  binary floats are rejected. An ordinary string remains a string. Token
  convenience methods such as `transfer` also accept decimal text. V2
  contract reads decode to Python integers and `ContractingDecimal` values.
- In TypeScript pass `fixed("1.25")` from `@xian-tech/client` for a decimal
  and `9007199254740993n` for a wide integer. Keep amount input as text until
  conversion. Fractional or unsafe JavaScript numbers lose the source digits.
- For MCP token and DEX amount fields, pass decimal text or a safe integer.
  For generic MCP kwargs, pass `{"amount":{"__fixed__":"1.25"}}`. On the
  V2 wire, integers outside ±(2^53−1) use `{"__big_int__":"9007199254740993"}`.
  Wrapper text is canonical, with no exponent, plus sign, negative zero,
  redundant leading zeros or fractional trailing zeros.
- For a Xian–Solana bridge request, send `token_amount` as decimal text.
  Enforce the token's configured precision before converting Solana amounts
  to integer base units. Construct a Xian token transfer from the exact
  human-unit amount. [Bridge API](https://github.com/xian-technology/xian-bridge/blob/main/docs/API.md)

## Estimate, then submit only the authorized call

Use the same chain, sender, kwargs and nonce for the estimate and signed
call. For a quote, return the estimate and stop. This example assumes a
single serialized sender and an open client bound to the reviewed account
and network. Keep the approved inputs unchanged. Requote if the nonce
changes. A quote does not reserve a nonce.

```python
from decimal import Decimal
from xian_py import chi_to_supply
from xian_py.fees import execution_fee, fee_policy_from_simulation, fee_reservation

def quote_transfer(xian, recipient, amount_text):
    args = {"to": recipient, "amount": Decimal(amount_text)}
    nonce = xian.refresh_nonce()
    estimate = xian.estimate_chi("currency", "transfer", args, nonce=nonce)
    if estimate["simulation"].get("status") != 0:
        raise RuntimeError("Transfer simulation failed")
    policy = fee_policy_from_simulation(estimate["simulation"]) or xian.get_fee_policy()
    used = estimate["estimated"]
    budget = chi_to_supply(used, "currency", "transfer", max_tx_chi=policy["max_tx_chi"])
    return args, nonce, budget, execution_fee(used, policy), fee_reservation(budget, policy)

def submit_reviewed_transfer(xian, args, reviewed_nonce, approved_chi):
    if xian.refresh_nonce() != reviewed_nonce:
        raise RuntimeError("Requote and review the new nonce")
    return xian.send_tx(
        contract="currency", function="transfer", kwargs=args,
        chi=approved_chi, mode="checktx", wait_for_tx=True,
    )
```

- For automatic sizing omit `chi`. The SDK simulates with the signing nonce
  and raises `SimulationError` on a failed simulation. `chi_to_supply` adds
  2 chi. Pass the contract and function, because some calls get more: withdrawals
  from a validator, votes of `validators` and `governance`, DAO votes and
  `dao.cancel_payout`. Use the cap from the simulation. The default without
  a policy is 200,000. Blocks count supplied chi. An explicit `chi` overrides
  automatic sizing and must stay within the network's cap.
- The VM applies the governed `__chi_minimums` before the unused-chi
  charge. Fresh defaults are the greater of 250 chi and one chi per started
  16 bytes of the signed transaction. Keep the actual signer and envelope
  in the estimate. A budget below the minimum fails admission.
- The last two values from `quote_transfer` are the estimated execution fee
  and the full reservation in XIAN. For a paid transfer add the reservation
  to the amount when checking the balance. Actual execution can cost half
  of unused chi, rounded down, in addition to the work done. A failed
  execution can still pay fees. Only `tx_fee_mode == "free_metered"` waives
  fees. If the policy cannot be verified, report that the fee is unknown.
- For token helpers use `xian.token().transfer(recipient, amount, mode="commit")`.
  Check the recipient first: 64 lowercase hex characters without `0x`, or an
  existing contract. `send` and `token().transfer` refuse anything else. A plain
  contract call does not, and what a token sends there is lost.
  Pass an explicit reviewed amount to `xian.approve(contract=spender,
  token=token, amount=amount, mode="commit")`. The default allowance is large.
  Verify its receipt before the dependent action.

## Interpret the submission

| Observation | Action |
| --- | --- |
| `tx.receipt` exists | Check `tx.receipt.success`, `message` and `chi_used`. Finalized transactions include failures. |
| No receipt, `admission == "accepted"` | CheckTx passed. Await execution with `xian.wait_for_tx(tx.tx_hash)` if a hash is available. |
| Refused or rejected | Inspect `submitted`, `admission` and `message`. An earlier attempt with a lost response may have executed. |
| Timeout, unknown admission or cached duplicate | Preserve the hash and nonce. Resolve the original receipt before considering a replacement. |

A hash mismatch raises `RpcError`. Use the local hash in
`exc.details["tx_hash"]`. After a confirmed out-of-chi failure, refresh
state and re-estimate before any authorized retry. Keep a pending result
pending when a bounded wait expires.

With current admission rules, the first nonce can be 0 through 1,023.
Each later nonce must increase by 1 through 1,024 in block order. Committing
a higher nonce invalidates lower pending ones even on execution failure.
Let the SDK coordinate automatic submissions. An explicit nonce bypasses
its automatic reservation checks. Resolve `NonceReservationError` using
the original hash before continuing.

## Deploy tested source

Use `xian.deploy_contract(name="con_example", source=source, args=constructor_args,
mode="commit")`. The lower-level `submit_contract` takes `code` instead of
`source`. Use lowercase ASCII user names beginning with `con_` and only
letters, digits or underscores. The node compiles the source. Check the
receipt and verify the deployed source and constructor state before use.

## Finalized blocks and indexed data

On current Malachite builds, `get_block(height)` can read retained
committed history when the BDS route is disabled. A missing indexed row
does not trigger this fallback. The SDK and `watch_blocks()` report the
post-execution `app_hash`. The raw header at that height carries the
previous state commitment. Lookup by hash requires BDS.

For indexed reads verify `get_bds_status()` first. Require a running worker,
`index_ready` true, `db_status == "ok"`, no alerts and zero lag with the
indexed height equal to the observed chain tip. Node sync alone is insufficient.

These methods are the right choice when the node is running with BDS/indexed
reads enabled. The snippets use an open client and the public wallet address.
Use DEX candle `market_id` values reported by the indexer, often pair id values;
do not invent token-pair strings.

```python
blocks = xian.list_blocks(limit=20)
block = xian.get_block(100)
indexed_tx = xian.get_indexed_tx(tx_hash)
sender_txs = xian.list_txs_by_sender(address, limit=50)
contract_txs = xian.list_txs_by_contract("con_dex", limit=50)
events = xian.list_events("con_pairs", "Swap", limit=25)
state_history = xian.get_state_history(f"currency.balances:{address}", limit=25)
dev_rewards = xian.get_developer_rewards(address)
token_contracts = xian.get_token_contracts(limit=20)
token_balances = xian.get_token_balances(address, include_zero=False)
dex_candles = xian.list_dex_candles(market_id=market_id, interval="1m", limit=100)
```

For restartable event processing, start with `after_id=0`, process in
ascending order and checkpoint only committed work on that index. A live
`watch_blocks()` subscription can miss blocks during disconnects. Check
`get_bds_status()` and index coverage before interpreting missing history.

## Async reads

```python
import asyncio
from xian_py import XianAsync

async def inspect_async(rpc, address):
    async with XianAsync(rpc) as xian:
        return await asyncio.gather(
            xian.get_balance(address), xian.get_node_status()
        )
```

Await async writes and inspect the same submission fields. Keep one nonce
owner per account and chain when multiple tasks share a signer.

## Resources

- [xian-tech-py on PyPI](https://pypi.org/project/xian-tech-py/)
- [xian-technology/xian-py](https://github.com/xian-technology/xian-py)
- [xian-technology/xian-contracting](https://github.com/xian-technology/xian-contracting)
- [Python SDK guide](https://github.com/xian-technology/xian-docs-web/blob/main/tools/xian-py.md)
