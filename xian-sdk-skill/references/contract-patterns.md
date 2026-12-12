# Xian Contract Patterns

Current contract snippets for Xian smart contracts written in Python.

## Table of Contents

- [Basic Token](#basic-token)
- [Access Control](#access-control)
- [Pausable Contract](#pausable-contract)
- [State Patterns](#state-patterns)
- [Event Logging](#event-logging)
- [Time-based Logic](#time-based-logic)

## Basic Token

This example illustrates the XSC001 interface. Check it with the maintained
`xian-contracts/contracts/xsc001` checker. For a production token, define
recipient validation and precision policy before extending the example.

```python
Transfer = LogEvent(
    "Transfer",
    {
        "from": {"type": str, "idx": True},
        "to": {"type": str, "idx": True},
        "amount": {"type": decimal},
    },
)
Approve = LogEvent(
    "Approve",
    {
        "from": {"type": str, "idx": True},
        "to": {"type": str, "idx": True},
        "amount": {"type": decimal},
    },
)

balances = Hash(default_value=0)
approvals = Hash(default_value=0)
metadata = Hash()
operator = Variable()
total_supply = Variable(default_value=0)

@construct
def seed():
    operator.set(ctx.caller)
    total_supply.set(1_000_000)
    metadata["token_name"] = "My Token"
    metadata["token_symbol"] = "MTK"
    metadata["token_logo_url"] = ""
    metadata["token_logo_svg"] = ""
    metadata["token_website"] = ""
    balances[ctx.caller] = total_supply.get()

@export
def change_metadata(key: str, value: Any):
    assert ctx.caller == operator.get(), "Only operator can change metadata"
    metadata[key] = value

@export
def transfer(amount: decimal, to: str):
    assert amount > 0, "Amount must be positive"
    assert balances[ctx.caller] >= amount, "Insufficient balance"
    balances[ctx.caller] -= amount
    balances[to] += amount
    Transfer({"from": ctx.caller, "to": to, "amount": amount})

@export
def approve(amount: decimal, to: str):
    assert amount >= 0, "Cannot approve negative balances"
    approvals[ctx.caller, to] = amount
    Approve({"from": ctx.caller, "to": to, "amount": amount})

@export
def transfer_from(amount: decimal, to: str, main_account: str):
    assert amount > 0, "Amount must be positive"
    assert approvals[main_account, ctx.caller] >= amount, "Not approved"
    assert balances[main_account] >= amount, "Insufficient balance"
    approvals[main_account, ctx.caller] -= amount
    balances[main_account] -= amount
    balances[to] += amount
    Transfer({"from": main_account, "to": to, "amount": amount})

@export
def balance_of(address: str) -> decimal:
    return balances[address]

@export
def allowance(owner: str, spender: str) -> decimal:
    return approvals[owner, spender]
```

## Access Control

```python
owner = Variable()

@construct
def seed():
    owner.set(ctx.caller)

def only_owner():
    assert ctx.caller == owner.get(), "Only owner"

@export
def transfer_ownership(new_owner: str):
    only_owner()
    owner.set(new_owner)
```

## Pausable Contract

```python
paused = Variable(default_value=False)
owner = Variable()

@construct
def seed():
    owner.set(ctx.caller)

def only_owner():
    assert ctx.caller == owner.get(), "Only owner"

def when_not_paused():
    assert not paused.get(), "Contract is paused"

@export
def pause():
    only_owner()
    paused.set(True)

@export
def unpause():
    only_owner()
    paused.set(False)
```

## State Patterns

### Mapping with Default

```python
balances = Hash(default_value=0)
```

### Nested Mapping

```python
allowances = Hash(default_value=0)

@export
def allowance(owner: str, spender: str):
    return allowances[owner, spender]
```

### Mutable Variable Helpers

A `Variable` holding a dict supports `update(...)`; one holding a list supports
`append`, `extend`, `insert`, `remove`, `clear` and `pop`. Each call rewrites
the whole stored value. Item access on the `Variable` itself
(`settings["mode"] = mode`) is not supported: use `update`, or `get()`, change
the copy and `set(...)` it back.

```python
settings = Variable(default_value={})
queue = Variable(default_value=[])

@export
def configure(mode: str):
    settings.update({"mode": mode})

@export
def enqueue(item: str):
    queue.append(item)
```

## Event Logging

Use `LogEvent`, not a returned dict payload.

```python
Action = LogEvent(
    "Action",
    {
        "actor": {"type": str, "idx": True},
        "value": {"type": int},
    },
)

@export
def do_work(value: int):
    Action({"actor": ctx.caller, "value": value})
```

## Time-based Logic

For a caller-supplied deadline compare with consensus time. A minimum
escrow period needs a successor anchor from `time_checkpoints` protocol 1.
An idle chain can resume with a stale timestamp. Require a resolved anchor
before starting that period and test with a matching node keeper.

```python
@export
def expired(deadline: datetime.datetime) -> bool:
    return now >= deadline
```
