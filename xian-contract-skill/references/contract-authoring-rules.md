# Xian Contract Authoring Rules

Use this reference for V2 contract source. Check the selected build of
`xian-contracting` when deployment and local tooling disagree.

## Table Of Contents

- [Execution Model](#execution-model)
- [Language Subset](#language-subset)
- [Runtime Names](#runtime-names)
- [Decorators And Annotations](#decorators-and-annotations)
- [Storage](#storage)
- [Events](#events)
- [Cross-Contract Calls](#cross-contract-calls)
- [Numbers](#numbers)
- [Time](#time)
- [Randomness](#randomness)
- [Limits And Metering](#limits-and-metering)
- [Patterns](#patterns) including [custody time locks](#time-lock)

## Execution Model

Xian contracts use a restricted Python subset. They are parsed, linted,
compiled, and executed by the node's pinned runtime. Write deterministic source:
no filesystem, network, wall-clock, process, reflection, or host-environment
behavior.

Current repos target Python 3.14+, but contract authors should not use general
new Python features unless the Xian linter/runtime explicitly allows them.

## Language Subset

Allowed in normal contract code:

- assignments and augmented assignments, except augmented multiplication
  (`x *= y`; write `x = x * y`)
- arithmetic: `+`, `-`, `*`, `/`, `//`, `%`, `**`
- comparisons: `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not in`, `is`,
  `is not`
- boolean logic: `and`, `or`, `not`
- `if` / `elif` / `else`
- `for` and `while`
- `assert`
- top-level `def`
- `return`
- lists, dicts, tuples, list comprehensions, subscripts, and ordinary slices
- module-level `import some_contract` for non-stdlib modules; the name must
  be a valid contract name (`E026`) and not the contract itself (`E027`, checked
  at deployment)

Forbidden or unsafe:

- `class`
- `async` / `await`
- `lambda`
- `try` / `except` / `finally`
- `with`
- `yield`, `yield from`, and generator expressions
- `from x import y`
- nested function definitions
- imports inside functions
- stdlib/builtin imports such as `os`, `sys`, `json`, `datetime`, `decimal`
- names that start or end with `_`
- non-ASCII identifiers (string contents may contain any text)
- one-line compound statements such as `if ok: return value`
- set literals and set comprehensions. The `set` and `frozenset` names are
  allowed, but `{1, 2}` and `{x for x in xs}` are rejected.

Allowed builtins include:

```text
Exception False None True abs all any ascii bin bool bytearray bytes chr dict
divmod filter format frozenset hex int isinstance issubclass len list map
max min mul_div_ceil mul_div_floor oct ord pow quantize range reversed round
set sorted sqrt str sum tuple zip
```

Use the injected names below for the other supported runtime operations.

## Runtime Names

These names are injected and should be used directly:

- storage/runtime: `Variable`, `Hash`, `ForeignVariable`, `ForeignHash`,
  `LogEvent`, `ctx`, `Any`
- helper modules/values: `datetime`, `decimal`, `hashlib`, `crypto`, `random`,
  `importlib`, `now`, `block_num`, `block_hash`

`decimal` is the Xian deterministic decimal constructor, not the Python stdlib
module. `datetime` is a deterministic bridge with `datetime.datetime(...)`,
`datetime.timedelta(...)`, and unit constants such as `datetime.DAYS`.

Context fields commonly used in authored contracts:

- `ctx.caller`
- `ctx.signer`
- `ctx.this`
- `ctx.owner`
- `ctx.entry`
- `ctx.submission_name`

## Decorators And Annotations

Valid decorator forms:

- `@construct`
- `@export`
- `@export(typecheck=True)`
- `@export(typecheck=False)`

Rules:

- a contract needs at least one `@export`
- at most one `@construct`
- at most one decorator per function
- helper functions are top-level and undecorated
- every `@export` argument must be annotated; `*args: T` / `**kwargs: T`
  check each extra argument as `T`
- V2 export names and named parameters, including keyword-only arguments,
  follow `[A-Za-z][A-Za-z0-9_]*` on the wire (`E025`). Avoid underscores at
  either end of identifiers in expressions (`E002`).
- return annotations are optional, but when present must use an allowed
  annotation type

Allowed annotation bases:

- `Any`
- `bool`
- `bytearray`
- `bytes`
- `datetime.datetime`
- `datetime.timedelta`
- `dict`
- `decimal`
- `frozenset`
- `int`
- `list`
- `set`
- `str`

Subscripted annotations are accepted when the base is allowed, such as
`list[int]` or `dict[str, int]`.

Use `decimal` for user-facing decimal quantities. Runtime values can encode more
types than the annotation surface; leave return annotations off when returning a
valid but awkward nested value.

## Storage

Declare storage explicitly at module level:

```python
counter = Variable(default_value=0)
balances = Hash(default_value=0)
settings = Hash()
```

Rules:

- `Variable`, `Hash`, `ForeignVariable`, `ForeignHash`, and `LogEvent` must be
  explicit module-level declarations. `Variable`, `Hash`, and `LogEvent` calls
  are only accepted as the whole value of `name = X(...)` at module level,
  outside `if` and loops (`E022`).
- Tuple unpacking for ORM declarations is rejected.
- Do not pass `contract=` or `name=` to `Variable`, `Hash`, or `LogEvent`; the
  compiler/runtime injects them.
- Use keyword arguments only; positional, `*args`, and `**kwargs` arguments are
  rejected (`E023`), as are unknown options. `LogEvent` takes exactly an event
  name and a params schema, positionally or as `event=` and `params=`.
- Write annotations unquoted; containers are `list[T]`, `set[T]`,
  `frozenset[T]` or `dict[K, V]` (`E016`, `E018`).
- No statement after a line holding only `\` or after a form feed (`E028`); no
  `break`/`continue` outside loops, `return` outside functions, or augmented
  assignment to a tuple or list (`E029`).
- `ForeignVariable`/`ForeignHash` need `foreign_contract=` and `foreign_name=`
  and reject `contract=`/`name=` (`E023`).
- `ForeignVariable` and `ForeignHash` are read-only.
- Keep storage names short: admission rejects a `Variable` name longer than
  446 bytes and a `Hash` name longer than 445 bytes (`E024`), so that
  `contract.name` always fits a storage key.
- `Hash` supports at most 16 key dimensions.
- Hash key components must not contain `:` or `.`.
- The whole storage key (`contract.hash:key1:key2`, UTF-8 bytes) must be at
  most 511 bytes. Longer full keys fail on write and read as missing if
  the hash component fits. Exceeding the key or prefix rendering limit
  fails the transaction even on reads and scans.
- `Variable.set(None)` deletes the value. A local `get()` immediately returns
  the declared default. A foreign read returns `None`.
- A `Variable` holding a dict supports `update(...)`; one holding a list
  supports `append`, `extend`, `insert`, `remove`, `clear` and `pop`. Item
  access on the `Variable` itself is not supported: `get()`, change the copy,
  then `set(...)`.
- Hash slices are forbidden.
- `key in my_hash` is forbidden.
- `h[a], h[b] = h[b], h[a]`, `h[a] = h[b] = v` and `for h[a] in values` write
  each entry. A helper in the same contract can write to a hash passed to it.
- Missing hash keys return the configured `default_value`, otherwise `None`.

Recommended existence pattern:

```python
pool = pools[pool_id]
assert pool is not None, "Missing pool"
```

Avoid:

```python
if pool_id in pools:
    ...
```

## Events

Prefer the positional `LogEvent("Name", params)` style:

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

`indexed(str)` is also present in current contracts, but the dict form makes the
indexing decision explicit and is easier for agents to modify safely.

Rules:

- at most three indexed parameters
- every declared parameter must be emitted
- no unexpected emitted parameters
- emitted values must match declared types
- each emitted value must be at most 1024 bytes once string-encoded

Prefer `str`, `int`, `decimal` and `bool` event values; they are what wallets
and indexers consume. The runtime also accepts `bytes`, `bytearray`, `set`
and `frozenset` values, but not `datetime` or `timedelta` (store or return
those instead).

Emit events after state changes that consumers care about:

```python
Transfer({"from": ctx.caller, "to": to, "amount": amount})
```

## Cross-Contract Calls

A token transfer spends the calling contract’s balance. Restrict both the
caller and token before resolving a dynamic target. In this example the
constructor pins a trusted token and the deployer controls payouts.

```python
owner = Variable()
asset = Variable()

@construct
def seed(token_name: str):
    owner.set(ctx.caller)
    asset.set(token_name)

@export
def pay(to: str, amount: decimal):
    assert ctx.caller == owner.get(), "Only owner"
    assert amount > 0 and to != "", "Invalid payout"
    token = importlib.import_module(asset.get())
    token.transfer(amount=amount, to=to)
```

Contract names imported with `importlib.import_module(...)` must be lowercase,
contain only alphanumeric characters or `_`, not start with `_`, and not be
digits-only.

Use `ForeignVariable` or `ForeignHash` when the contract only needs read-only
foreign state:

```python
currency_balances = ForeignHash(
    foreign_contract="currency",
    foreign_name="balances",
)
```

When trusting another contract's interface matters, enforce the shape before
calling:

```python
token = importlib.import_module("currency")
required = [
    importlib.Func("transfer", args=("amount", "to")),
    importlib.Var("balances", Hash),
]
assert importlib.enforce_interface(token, required)
```

## Numbers

Use `int` for integer counts and `decimal` for amounts with fractional units.
Integers have magnitude below 2^512. Decimals have magnitude below 10^61
and at most 30 fractional places. Decimal multiplication and numeric `/`
truncate toward zero at 30 places. Integer `//` rounds down. Use `quantize(value,
places, mode)` with a scale of 0–30 and `floor`, `ceil`, `toward_zero`, or
`half_even`. `round(x)` and `round(x, n)` follow Python (half to even;
`round(decimal)` is an int, `round(decimal, n)` a decimal, `n` may be
negative). The `sqrt` helper floors a square root to the decimal grid.
`mul_div_floor` and `mul_div_ceil` divide an exact integer product by a
positive integer and apply the named rounding rule. Only integers support
`//` and `%`. A decimal parameter accepts an exactly representable integer.
Integer parameters reject decimals, even whole decimals. Booleans and strings
retain their own types. Overflow or division by zero fails the call and
rolls back its writes. `str(value)` of a decimal is plain fixed-point text
with no exponent and no trailing fractional zeros (`str(decimal("1e6"))` is
`"1000000"`). See the [protocol numeric specification](https://github.com/xian-technology/xian-meta/blob/main/docs/NUMERIC_PROFILE_V2.md).

```python
price = 10.5
fee = decimal("0.0025")
total = price + fee
```

Guidance:

- Do not model token amounts as integer base units unless the product
  specifically needs that.
- Avoid binary-floating-point assumptions: contracts have no floats
  (`float()` is unavailable) and `random.random()` returns a 30-digit decimal.
- Keep arithmetic explicit and bounded.
- Validate positive amounts and sufficient balances before writes.

## Time

Use `now` to evaluate an explicit chain-time deadline:

```python
@export
def has_passed(deadline: datetime.datetime):
    return now >= deadline
```

This is a caller-supplied deadline query, not a custody withdrawal. For a
minimum holding period, use the successor-anchored Time Lock pattern below.

Rules and consequences:

- `now` is consensus block time, not validator wall-clock time.
- every transaction in the same block sees the same `now`
- time moves only when a block is committed: a halted chain stands still, and the
  first block after a gap can carry an older timestamp
- time-based logic runs only when a transaction executes
- use `datetime.timedelta(...)` directly; do not `import datetime`

Avoid designs that assume autonomous background execution at a specific time.

## Randomness

Use deterministic random only for low-stakes or game-like logic:

```python
@export
def roll() -> int:
    random.seed()
    return random.randint(1, 6)
```

`random.random()` returns a decimal in [0, 1) with 30 fractional digits
(`randbelow(10**30) / 10**30`), not Python's 53-bit float.

It is deterministic and predictable from public inputs. Do not use it for
security, lotteries with value, validator selection, or secret generation.

## Limits And Metering

For the selected build, check `xian_vm_core.runtime_info("xian_vm_v2")`.
The following limits target `xvm-execution-23`, `xvm-gas-8` and
`xian-admission-11`. Verify them against the deployed revision.

For signed approvals use `crypto.verify_account(owner, message, signature)`.
It checks both signatures against the account's current keys and epoch. An
account's first transaction stores its keys, so the check returns `False` before
it. Bind the chain, contract, terms, deadline and nonce, and consume the nonce
on success.

- execution depth (recursion plus cross-contract reentry): 128 frames
- max hash dimensions: 16
- max storage key size (whole key, UTF-8): 511 bytes
- max contract source submission size: 128 KiB
- metered writes must total less than 128 KiB across the transaction, including nested constructors and event fields
- max entries in a list or tuple built from an iterable or by repetition: 131,072
  (`range(...)` itself is lazy and has no entry limit)
- max binary allocation / string repetition size: 128 KiB
- with metering enabled, the entry function's encoded return value must be
  smaller than 128 KiB

Execution costs use raw meter units (`execution_chi = raw // 1000 + 5`).
For metered transactions, the VM applies the governed `__chi_minimums`
to both successful and failed calls. Before any unused-chi charge, take the
maximum of execution chi, `min_tx_chi` and
`ceil(signed_wire_bytes / bytes_per_chi)`. Fresh genesis sets those two
parameters to 250 and 16 respectively. A supplied budget below the minimum
fails admission. Use the actual signer and nonce when simulating.

On paid transactions the receipt’s `chi_used` includes half the unused
supply rounded down. Use the simulation for sizing and the receipt for
accounting.

- reads: 2 units / byte
- writes: 25 units / byte
- transaction bytes: 1 unit / byte
- return values: 25 units / encoded byte

Size-dependent work is element work at 24 raw units per unit (gas schedule
`xvm-gas-8`): per comparison, per container member copied or allocated, per
node of a value crossing a contract boundary, per 64 bytes of text copied, per
128 bytes compared, per 8 bytes searched or copied by string operations
(`find`, `in`, `replace`, `split(sep)`, `join`, slicing) and per 2 bytes of
per-character work (`upper()`, `isdigit()`, `int(text)`). Dictionary lookups and
updates are hash-indexed and do not grow with dictionary size. `Hash.all()`,
`Hash.clear()` and `clone_from` cost 2,560 raw units per scanned entry.

Loading a module's canonical IR charges 2 raw units per byte of its IR and
storage key before parsing, once per module per transaction. Static imports and
dynamic loads share the same limits of 512 modules and 16 MiB of aggregate IR,
including with metering disabled.

Budget limits: the chain's genesis fee policy caps one transaction at
`max_tx_chi` (200,000 chi by default) and one block at `max_block_chi`
(3,000,000 by default, counted over supplied chi); the VM never runs a V2 transaction past
1,000,000 chi. Clients supply the simulated chi plus a margin: 2 chi, or more
for votes and validator withdrawals.

Practical guidance:

- keep keys compact
- avoid large return dicts and giant event fields
- avoid write-heavy loops over unbounded user-controlled data
- cache repeated reads into local variables and write once
- keep each export well below 200,000 chi; paginate scans and batch across calls
- grow lists with `append`, not `items += [x]`

## Patterns

### Permission Guard

```python
owner = Variable()

@construct
def seed():
    owner.set(ctx.caller)

def require_owner():
    assert ctx.caller == owner.get(), "Only owner"
```

### Efficient State Update

Prefer:

```python
sender = ctx.caller
balance = balances[sender]
assert balance >= amount, "Insufficient balance"
balances[sender] = balance - amount
```

over repeatedly reading/writing the same key.

### Time Lock

A minimum custody period needs the canonical `time_checkpoints` protocol-1
service and a matching fresh-chain node keeper. The first block after idle can
carry a stale consensus timestamp. Request the current positive height before
receiving funds, then wait for its immutable successor anchor. A pending anchor
is `None`; keep the position locked until it is available. The node records it
automatically, with no extra user activation transaction.

Read readiness and resolved timers through direct contract/RPC views. The BDS
index follows the chain with a delay, so use it for history only.

This fixed seven-day gate refuses to reset an existing position. It demonstrates
timing/state guards and transfers no tokens; add verified escrow receipt and
settlement around those guards when implementing custody.

```python
import time_checkpoints

lock_heights = Hash(default_value=None)

@export
def lock():
    assert lock_heights[ctx.caller] is None, "Already locked"
    version = time_checkpoints.get_protocol_version()
    assert isinstance(version, int) and not isinstance(version, bool) and version == 1, (
        "Unsupported time service"
    )
    height = time_checkpoints.request_anchor()
    assert isinstance(height, int) and not isinstance(height, bool) and height == block_num, (
        "Invalid checkpoint height"
    )
    lock_heights[ctx.caller] = height
    # Receive and verify escrow only after these guards.

@export
def unlock():
    height = lock_heights[ctx.caller]
    assert height is not None, "Nothing locked"
    anchor = time_checkpoints.get_anchor(height=height)
    assert anchor is not None, "Time anchor pending"
    assert now >= anchor + datetime.timedelta(days=7), "Too early"
    lock_heights[ctx.caller] = None
    # Settle position state before any token payout.
```

### Token-Like Transfer

```python
Transfer = LogEvent(
    "Transfer",
    {
        "from": {"type": str, "idx": True},
        "to": {"type": str, "idx": True},
        "amount": {"type": decimal},
    },
)

balances = Hash(default_value=0)

@export
def transfer(amount: decimal, to: str):
    assert amount > 0, "Amount must be positive"
    assert isinstance(to, str) and to.strip(), "Recipient must be non-empty"
    sender = ctx.caller
    sender_balance = balances[sender]
    assert sender_balance >= amount, "Insufficient balance"
    balances[sender] = sender_balance - amount
    balances[to] += amount
    Transfer({"from": sender, "to": to, "amount": amount})
```
