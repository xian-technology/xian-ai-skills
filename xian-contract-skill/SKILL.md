---
name: xian-contract
description: Design, write, review and test Xian V2 smart contract source. Use for restricted Python, storage, permissions, LogEvent, token standards, chain time and ContractingClient tests.
---

# Xian contract authoring

Use this for source executed on chain. For a Python application calling
deployed exports, use `xian-tech-py`. Compiler or VM changes belong in
`xian-contracting`.

## Default Workflow

1. Convert the request into a contract spec:
   - contract name, normally `con_*` for user-deployed contracts
   - actors and permissions
   - exported functions and argument types
   - state variables and hash keys
   - invariants and failure messages
   - events that wallets, indexers, or bots should consume
   - time, randomness, cross-contract, or token-standard needs
2. Before starting a new implementation, search Xian Hub by purpose and
   contract name when available. Use `hub_search_packages` and `hub_get_release`
   or the Hub catalog. Compare the whole release and its dependencies with
   the spec. Reuse a matching pin or change the owning source. Explain any
   gap that warrants a new implementation. The `xian-hub` skill covers verification.
3. Consult the [authoring rules](references/contract-authoring-rules.md) for
   supported syntax, storage limits, events and cross-contract calls.
   For a minimum custody period, use the [successor anchor pattern](references/contract-authoring-rules.md#time-lock).
   An idle chain’s first timestamp can predate the deposit.
4. Write the smallest explicit contract that satisfies the spec.
5. Write local tests with `ContractingClient` before adding deployment code.
6. If the user needs deployment, use source-backed deployment through
   `xian-py` and do not introduce public RPC defaults.

## Contract Shape

Start from this structure and add only the exports the spec needs:

```python
OwnerChanged = LogEvent(
    "OwnerChanged",
    {
        "old_owner": {"type": str, "idx": True},
        "new_owner": {"type": str, "idx": True},
    },
)

owner = Variable()

@construct
def seed(initial_owner: str = ""):
    if initial_owner == "":
        owner.set(ctx.caller)
    else:
        owner.set(initial_owner)

def require_owner():
    assert ctx.caller == owner.get(), "Only owner"

@export
def transfer_ownership(new_owner: str):
    require_owner()
    assert new_owner != "", "Owner required"
    old_owner = owner.get()
    owner.set(new_owner)
    OwnerChanged({"old_owner": old_owner, "new_owner": new_owner})

@export
def get_owner() -> str:
    return owner.get()
```

Authorize the immediate caller with `ctx.caller`. Across a contract call,
`ctx.signer` remains the original transaction signer. Check both for actions
restricted to direct account calls. Treat an address as an account identifier.
Hybrid accounts can rotate signing keys without changing that address.

## Hard Rules To Apply While Writing

- Do not import ordinary Python stdlib modules. Runtime names such as
  `datetime`, `decimal`, `random`, `hashlib`, `crypto`, `importlib`, `now`,
  `block_num`, and `block_hash` are injected.
- Use only `@construct`, `@export`, or `@export(typecheck=True|False)`.
- Use at most one decorator per function and at most one `@construct`.
- Include at least one `@export`.
- Annotate every exported argument.
- Keep helper functions top-level. Do not write classes, async functions,
  lambdas, nested functions, `try`, `with`, generators, or `from ... import`.
- Use ASCII identifiers without leading or trailing underscores. Export names
  and named parameters must start with an ASCII letter (`E025`).
- Declare `Variable`, `Hash`, and `LogEvent` only as `name = X(...)` at module
  level, with keyword arguments (`LogEvent` name/params are positional).
- Do not use one-line compound statements (`if ok: return value`) or `x *= y`.
- Do not use `in` with `Hash`; read the key and compare with `None` or the
  configured default value.
- Do not pass `contract=` or `name=` to `Variable`, `Hash`, or `LogEvent`.
- Keep hash keys free of `:` and `.` and the whole storage key
  (`contract.hash:key`) within 511 bytes; keep return payloads small.
- Do not index a `Variable` (`settings["k"] = v`); use `settings.update(...)`
  or `get()`/`set(...)`.

## State And Events

Use explicit storage declarations:

```python
counter = Variable(default_value=0)
balances = Hash(default_value=0)
metadata = Hash()
```

Use `ForeignVariable` and `ForeignHash` only for read-only state from another
contract. Use `importlib.import_module(...)` when you need to call another
contract export.

Prefer `LogEvent("Name", params)` with at most three indexed parameters:

```python
Transfer = LogEvent(
    "Transfer",
    {
        "from": {"type": str, "idx": True},
        "to": {"type": str, "idx": True},
        "amount": {"type": decimal},
    },
)
```

Emit every declared field and no extra fields:

```python
Transfer({"from": ctx.caller, "to": to, "amount": amount})
```

## Numbers, Time, And Randomness

- Use `int` for counts and `decimal` for fractional amounts. V2 source
  literals such as `1.005` retain their digits. Numeric `/` and decimal
  multiplication truncate toward zero at scale 30. Use
  `quantize(value, places, "half_even")` when settlement calls for ties to even;
  `round(x, n)` follows Python (half to even, `n` may be negative). There are
  no floats: `random.random()` returns a 30-digit decimal in [0, 1).
- `str(value)` of a decimal is plain fixed-point text without exponent or
  trailing fractional zeros (`"1000000"`, `"1.5"`), safe to embed in signed
  messages.
- Use `now` for chain time. Do not call wall-clock APIs.
- On on-demand networks, time advances only when blocks are produced.
- Use `datetime.timedelta(...)` directly when needed; do not import
  `datetime`.
- Use `random.seed()` before deterministic random helpers, and only use them
  for low-stakes/game-like behavior. They are not secret randomness.

## Local Tests

Use the `xian-contracting` source checkout for native V2 tests. Run
`uv sync --project xian-contracting --frozen --group dev` from its parent
directory. The standard local client uses the same numeric rules as a fresh
V2 chain. Test the public exports in isolated storage.
[Contract source setup](https://github.com/xian-technology/xian-docs-web/blob/main/getting-started/dev-environment.md#contract-only-setup)

```python
from pathlib import Path

import pytest
from contracting.local import ContractingClient

CONTRACT = Path("contracts/con_example.s.py").read_text()

@pytest.fixture
def client(tmp_path):
    with ContractingClient(signer="alice", storage_home=tmp_path) as c:
        c.submit(CONTRACT, name="con_example")
        yield c

def test_owner_can_transfer_ownership(client):
    contract = client.get_contract_proxy("con_example")
    result = contract.transfer_ownership(new_owner="bob", return_full_output=True)
    assert result["status_code"] == 0
    event, = result["events"]
    assert event["event"] == "OwnerChanged"
    assert event["data_indexed"] == {"old_owner": "alice", "new_owner": "bob"}
    assert contract.get_owner() == "bob"

def test_non_owner_rejected(client):
    contract = client.get_contract_proxy("con_example")
    with pytest.raises(AssertionError, match="Only owner"):
        contract.transfer_ownership(new_owner="mallory", signer="mallory")
    assert contract.get_owner() == "alice"

def test_empty_owner_rejected(client):
    contract = client.get_contract_proxy("con_example")
    result = contract.transfer_ownership(new_owner="", return_full_output=True)
    assert result["status_code"] == 1
    assert result["writes"] == {} and result["events"] == []
    assert contract.get_owner() == "alice"
```

From the directory containing `contracts/` and `test_contract.py`, run
`uv run --project /path/to/xian-contracting --no-sync pytest -q test_contract.py`.
Use `return_full_output=True` to inspect writes, events, chi and rejection
status. Without it, the proxy raises contract failures directly. Submit
dependencies before the caller. For custody, cover a missing anchor, early
release, the exact boundary, a second withdrawal and a failed payout.

## Deployment Snippet

Use this function only for an authorized deployment with a funded SDK
signer supplied locally. Compare the RPC network to the intended chain
and deploy the tested source. Keep private keys out of examples and logs.

```python
from pathlib import Path
from xian_py import Xian

def deploy(rpc, expected_chain, wallet):
    source = Path("contracts/con_example.s.py").read_text()
    with Xian(rpc, wallet=wallet) as xian:
        if xian.chain_id != expected_chain:
            raise ValueError("Unexpected chain")
        tx = xian.deploy_contract(
            name="con_example",
            source=source,
            args={"initial_owner": wallet.public_key},
            mode="checktx",
            wait_for_tx=True,
        )
        if tx.receipt is None or not tx.receipt.success:
            raise RuntimeError(tx.tx_hash, tx.admission, tx.message)
        return tx.tx_hash, xian.call("con_example", "get_owner", {})
```

Compare the returned owner with the intended address. If the receipt is
missing, reconcile the original hash before considering another submission.

Omit `chi` so the SDK simulates the deployment and supplies the simulated chi
plus a 2-chi margin up to the SDK cap. On revision 21, the metered
minimum depends on the signed size and `__chi_minimums`. See
[limits and metering](references/contract-authoring-rules.md#limits-and-metering).
An explicit
`chi` must stay within the chain's per-transaction cap (`max_tx_chi`, 200,000
chi by default); CheckTx rejects anything larger.

Do not hardcode public RPC endpoints or public chain IDs in examples.

## Final Checklist

Before handing back contract code:

- Check every exported argument is annotated with an allowed type.
- Check every storage declaration is explicit and module-level.
- Check all writes are permissioned or intentionally public.
- Check every external call has a clear trust/permission assumption.
- Check events match the fields consumers need.
- Check time logic is evaluated during transactions, not assumed to run in the
  background.
- Check the contract has local tests for success paths and rejected paths.
- Check every export stays well below the 200,000-chi default per-transaction
  cap: bounded loops, paginated scans, no whole-`Hash` scans on user paths.
- Check source-backed deployment examples use `deploy_contract(...)`.

## Resources

- [xian-technology/xian-contracting](https://github.com/xian-technology/xian-contracting)
- [xian-technology/xian-contracts](https://github.com/xian-technology/xian-contracts)
- [xian-technology/xian-py](https://github.com/xian-technology/xian-py)
