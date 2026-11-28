---
name: xian-node
description: Operate current Xian nodes with xian-tech-cli and xian-stack. Use when creating or joining manifest-backed networks, running validator or indexed/BDS profiles, managing optional sidecars, and inspecting runtime health.
---

# Xian Node Skill

Use this skill for the current Xian operator flow. The current implementation is
manifest/profile driven: `xian network create` and `xian network join` write
operator artifacts, `xian node init` materializes the CometBFT home, and
`xian node start|stop|status|health|endpoints` delegates runtime work to
`xian-stack`. `xian setup node` is the interactive (or `--plan`/`--yes`)
wrapper around the same steps.

There is no active public network for the current codebase. The checked-in
`mainnet` manifest in `xian-configs` is a draft launch-rehearsal recipe that
builds the node locally; it is not a live network. Real networks are
operator-managed: join them from the coordinator's accepted manifest with
`--network-manifest`.

Important packaging detail:

- install package: `xian-tech-cli`
- command name: `xian`

## Installation

For the unreleased V2 defaults, use matching sibling checkouts of
`xian-cli`, `xian-py`, `xian-contracting`, `xian-abci`, `xian-configs`
and `xian-stack`. Run these commands from the workspace root. In the
examples below, `xian` refers to `xian-cli/.venv/bin/xian`.
[Workspace installation](https://github.com/xian-technology/xian-docs-web/blob/main/node/installation.md#prepare-the-workspace)

```bash
uv sync --project xian-cli --frozen
uv run --project xian-cli --no-sync xian --help
```

## Core Model

Xian node operations are split across:

- `xian-cli` for operator workflows and node profiles
- `xian-stack` for the runtime backend and Docker services
- `xian-configs` network manifests and templates for pinned release images,
  release provenance, default services, and network metadata
- `xian-abci` for deterministic node-home/config rendering

Default production posture:

- canonical networks use manifest-pinned registry images
- development/private networks default to or can opt into `local_build`
- templates prefill profile defaults; explicit CLI flags override templates
- Python package workflows use uv. Do not introduce Poetry, Pipenv, or
  manually-managed virtualenv instructions.
- `--restore-snapshot` is only valid when a snapshot URL is configured on the
  network/profile or passed with `--snapshot-url`.

## Quick Reference

```bash
# Inspect current templates and generate validator key material
xian network template list
xian keys validator generate --out-dir ./keys/validator-1

# Join an operator-managed network from its accepted manifest
xian network join validator-1 \
  --network private-net \
  --network-manifest /path/to/private-net/manifest.json \
  --template validator \
  --moniker "validator-1" \
  --validator-key-ref ./keys/validator-1/validator_key_info.json \
  --init-node

# Start and inspect
xian node start validator-1
xian node status validator-1
xian node endpoints validator-1
xian node health validator-1
xian doctor validator-1

# Stop
xian node stop validator-1
```

`--network` names the network; `--network-manifest` points at the accepted
manifest and overrides local and canonical lookup. Without it the CLI resolves
`./networks/<name>/manifest.json` and then the `xian-configs` checkout
(`local`, `mainnet`). Do not treat the checked-in `mainnet` manifest as a
live network, make it a public default, or
add public endpoints unless an accepted launch manifest and launch gates
explicitly say to do so.

## Join A Manifest-Backed Network

Generate standalone validator material through the CLI when you need explicit
key custody before creating a profile:

```bash
xian keys validator generate --out-dir ./keys/validator-1
```

### Validator Example

```bash
xian network join validator-1 \
  --network private-net \
  --network-manifest /path/to/private-net/manifest.json \
  --template validator \
  --moniker "validator-1" \
  --validator-key-ref ./keys/validator-1/validator_key_info.json \
  --stack-dir ../xian-stack \
  --init-node

xian node start validator-1
xian node status validator-1
xian node endpoints validator-1
```

### BDS Node Example

```bash
xian network join bds-1 \
  --network private-net \
  --network-manifest /path/to/private-net/manifest.json \
  --template validator \
  --moniker "bds-1" \
  --enable-bds \
  --enable-dashboard \
  --enable-monitoring \
  --stack-dir ../xian-stack \
  --init-node

xian node start bds-1
xian node health bds-1
```

Bootstrap by replaying blocks from genesis or restoring a verified full
node-store snapshot containing both Xian application state and CometBFT
consensus stores. Leave CometBFT peer state sync disabled. To restore a
snapshot, pass it explicitly or use one configured in the manifest/profile:

```bash
xian network join validator-1 \
  --network private-net \
  --network-manifest /path/to/private-net/manifest.json \
  --template validator \
  --validator-key-ref ./keys/validator-1/validator_key_info.json \
  --snapshot-url https://example.invalid/xian-snapshot.tar.gz \
  --snapshot-signing-key REPLACE_WITH_TRUSTED_ED25519_PUBLIC_KEY \
  --init-node \
  --restore-snapshot
```

## Local Build Override

Use this when you explicitly want the local checked-out repos instead of the
published canonical image.

```bash
xian network join dev-validator \
  --network private-net \
  --network-manifest /path/to/private-net/manifest.json \
  --template validator \
  --moniker "dev-validator" \
  --node-image-mode local_build \
  --generate-validator-key \
  --init-node
```

## New Network / Private Network

Use the V2 contract bundle and matching node build for a fresh
`xian_vm_v2` network. Generate genesis once and distribute the same file,
chain ID and runtime pins to every validator. Current Python and TypeScript
network SDKs target V2 by default. A client that queries or signs for a
V1 test fixture must select V1 explicitly and use the fixture's RPC.

```bash
xian network template list
xian network create localnet-1 \
  --chain-id xian-localnet-1 \
  --template single-node-dev \
  --bootstrap-node localnet-1 \
  --generate-validator-key \
  --init-node

xian node start localnet-1
xian node status localnet-1
```

Use `xian network create` when you need a new private network definition rather
than joining an existing one. `single-node-dev` enables BDS, read-only
GraphQL/GraphiQL, the dashboard, Prometheus and Grafana, with five-second
periodic blocks. `validator` is the lean shared-network shape: the node plus
monitoring, every port on loopback; add `--enable-bds`, `--enable-dashboard`
and other layers per node.

The chain fee policy is chosen here and nowhere else. `__fee_policy` holds
`tx_fee_mode`, `max_tx_chi` and `max_block_chi` in every fee mode (defaults
`paid_metered`, 200,000 and 500,000 chi); `network create` and
`setup node --mode local` take `--tx-fee-mode`, `--max-tx-chi` and
`--max-block-chi`, and the manifest records the canonical `fee_policy`. The
rules are `0 < max_tx_chi <= max_block_chi <= 10,000,000`, with `max_tx_chi`
at most the VM ceiling of 1,000,000. Node profiles and `xian.toml` that set any
of these keys are rejected, and `network join` has no fee flags. The block cap
counts the chi each transaction supplies, so clients that oversupply chi reduce
block capacity. The fee price (chi per XIAN) is chain state too: the
`chi_cost` contract's `S["value"]`, seeded in genesis and changed only by a
validator `chi_cost_change` vote. In `xian-stack` the genesis inputs are
`XIAN_TX_FEE_MODE`, `XIAN_MAX_TX_CHI` and `XIAN_MAX_BLOCK_CHI`.

## Execution Policy And Upgrades

Genesis commits `__execution_policy`: execution revision `xvm-execution-16`,
gas schedule `xvm-gas-7`, bytecode `xvm-2`, set codec `xian-set-1`, contract
admission `xian-admission-5` and transaction admission
`xian-fastpath-admission-4`. The node checks that exact record in genesis, in
persisted state and against its native runtime before it bootstraps contracts
or replaces state, and refuses to start on any mismatch. Each execution
revision changes transaction results or app hashes (revision 14 also uses state
root `xian-state-root-v3`), so a node home created under an earlier revision
cannot be started with a newer image: start a fresh chain, or replay old
history with its own pinned image. BDS spools/snapshots and application
snapshots carry the policy and are rejected across revisions.

The `zk` runtime feature (`__runtime_features.zk`, set in genesis) is chain
state too. The strict hybrid account profile pins it off. On compatible
classical profiles, governance can switch it with a state patch. Before a patch enables
it, install the native zk verifier
(`xian-tech-abci[zk]`) on every validator: a node without it halts at the
activation block (state untouched) and resumes after the install and a
restart; startup and snapshot import refuse a zk-enabled state on it the same
way. With zk off, zk contract deploys and calls fail with ordinary receipts and
the chain keeps running.

Blocks always execute serially. The speculative parallel executor and its
`parallel_execution_*` settings were removed; a `xian.toml` that still sets
one of those keys is rejected at startup, and the CLI no longer offers the
flags.

## Optional Runtime Layers

The node profile can enable:

- `--enable-bds` for BDS/indexed reads
- `--enable-dashboard` for the explorer/dashboard service
- `--enable-monitoring` for Prometheus and Grafana
- `--enable-intentkit` for the optional `xian-intentkit` sidecar stack
- `--enable-dex-automation` for the optional deterministic DEX automation
  sidecar
- `--enable-shielded-relayer` for the optional proof-bound shielded submission
  relayer

Example:

```bash
xian network join agent-node \
  --network private-net \
  --network-manifest /path/to/private-net/manifest.json \
  --template validator \
  --enable-bds \
  --enable-dashboard \
  --enable-monitoring \
  --enable-intentkit \
  --enable-dex-automation \
  --enable-shielded-relayer \
  --init-node
```

Runtime tuning that belongs in the profile is also exposed here:

- `--enable-pruning` / `--blocks-to-keep`
- `--simulation-enabled`, `--simulation-max-concurrency`,
  `--simulation-timeout-ms`, and `--simulation-max-chi` (optional and unset
  by default: the node then simulates with the chain's `max_tx_chi`; a set
  cap can only lower it)
- `--block-policy-mode` and `--block-policy-interval`
- `--app-log-level`, `--app-log-json`, `--app-log-rotation-hours`, and
  `--app-log-retention-days`

## What `node status` Should Tell You

The current status flow is richer than a simple process check. It should be the
first command you reach for.

```bash
xian node status validator-1
```

Expect it to surface:

- profile/network identity
- runtime/backend reachability
- current image mode and image references
- manifest-derived release provenance when present
- dashboard / monitoring / intentkit reachability when enabled
- BDS, DEX automation, and other optional sidecar reachability when enabled
- effective snapshot and node-home initialization posture
- latest block age so stalled nodes are visible even when RPC responds

## Endpoints and Health

```bash
xian node endpoints validator-1
xian node health validator-1
```

The node's application metrics listen on `0.0.0.0:9108` inside the container.
The profile's `advanced.metrics.host` and `advanced.metrics.port` only choose
the host-side publish address and port (default `127.0.0.1:9108`; stack env
`XIAN_APP_METRICS_HOST`/`XIAN_APP_METRICS_PORT`). A non-loopback host needs the
stack's public-metrics opt-in.

Use:

- `node endpoints` for local URLs
- `node health` for machine-readable live checks
- `node status` for the operator summary
- `doctor` for broader workspace, profile, live-health, and recovery preflight

```bash
xian doctor validator-1
xian doctor validator-1 --skip-live-checks
xian snapshot restore validator-1
xian recovery validate ./recovery-plan.json validator-1
xian recovery apply ./recovery-plan.json validator-1 --dry-run
```

`xian recovery validate|apply` checks and applies an operator recovery plan to
a local node home (with a pre-recovery backup unless `--skip-backup`).

Only run `snapshot restore` when the effective network/profile has a snapshot
URL or you pass one explicitly.

## Remote Deployment

Prepare the node home with `xian node init` or `xian network join --init-node`,
then upload it with the `xian-deploy` playbooks. Point `xian_network_manifest`
at the accepted network manifest so deployment can check `config/genesis.json`
against its `genesis_sha256` pin when present.

If remote monitoring is enabled, pin the Stack release's
`xian-monitoring.tar` asset in the deployment inventory. Set
`xian_monitoring_bundle_source` to the HTTPS release asset URL or the
absolute path of a verified local copy on the Ansible controller. Set
`xian_monitoring_bundle_sha256` to the archive's expected SHA-256 from the
accepted release. The monitoring bundle pin is independent of the node
image digest.

## Direct Stack Backend

Use the raw backend only when you are working directly in `xian-stack` and need
to bypass the higher-level CLI. For operator workflows, use `xian-cli`. The CLI
uses `--enable-bds`; the raw backend uses `--bds-enabled`.

```bash
python3 ./scripts/backend.py start --no-bds-enabled --no-dashboard --no-monitoring
python3 ./scripts/backend.py status --no-bds-enabled --no-dashboard --no-monitoring
python3 ./scripts/backend.py endpoints --no-bds-enabled --no-dashboard --no-monitoring
python3 ./scripts/backend.py health --no-bds-enabled --no-dashboard --no-monitoring
python3 ./scripts/backend.py stop --no-bds-enabled --no-dashboard --no-monitoring
```

The CLI talks to the backend through the structured request contract
(`--request-json`). Do not duplicate CLI flag-to-backend translation in new
callers; either call the CLI or send the backend request object.

## Low-Level Config API

When changing node config rendering in `xian-abci` or `xian-stack`, use
`NodeConfigOptions` as the only ABCI config API:

```python
from xian.node_setup import NodeConfigOptions, render_node_configs

configs = render_node_configs(options=NodeConfigOptions(moniker="node-0"))
```

Do not add legacy keyword wrappers around `render_node_configs`,
`render_cometbft_config`, or `render_xian_config`.

## Localnet Validation

For a clean five-node topology smoke in `xian-stack` (the Make default is four
nodes):

```bash
LOCALNET_NODES=5 make localnet-init localnet-build localnet-up
python3 ./scripts/backend.py localnet-status --timeout-seconds 2
make localnet-down
```

For product-level validation, use the heavier harnesses:

```bash
make localnet-e2e
make localnet-node-report
make localnet-protocol-safety
```

`localnet-e2e` is a stronger signal than "five nodes started" because it
exercises contracts, indexing, governance, restart convergence, and
runtime-report behavior.

## Operational Guidance

- Prefer canonical manifest-backed images for real networks.
- Use `local_build` only when you intentionally need unreleased local code.
- Use BDS-enabled nodes when you need BDS, GraphQL, explorers, or indexed bot
  reads.
- Use the dashboard for human inspection, not as the only source of truth.
- Use `node health` and logs for automated checks and incident triage.
- Treat `.localnet/network.json` and generated validator keys as disposable
  local development material unless they were created explicitly for
  production custody.

## Resources

- [xian-tech-cli on PyPI](https://pypi.org/project/xian-tech-cli/)
- [xian-technology/xian-cli](https://github.com/xian-technology/xian-cli)
- [xian-technology/xian-stack](https://github.com/xian-technology/xian-stack)
- [xian node docs](https://docs.xian.org/node/)
