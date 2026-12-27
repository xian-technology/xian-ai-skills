---
name: xian-node
description: Run and diagnose native Xian Malachite localnets, prepare and deploy validators or replicas, check health, peers and disk growth, preview pruning and verify certified snapshots using xian-tech-cli, xian-stack and xian-deploy.
---

# Xian Node Skill

Use `xian network localnet` for development and `xian node malachite prepare`
for private operator deployments. The Rust node orders and certifies blocks.
A separate Xian application process executes transactions and serves application
queries over its Unix socket. SDKs use the node's RPC.

The `mainnet` manifest in `xian-configs` is a draft launch rehearsal. Keep
examples on loopback or use a private inventory approved by its operators.

## Diagnose an existing node first

Use the RPC of one node and the independently expected chain ID. With
the current CLI, run these read-only commands. In a source workspace,
prefix `xian` with `uv run --project xian-cli`.

```bash
xian node status --node-url "$RPC" --expect-chain-id "$CHAIN_ID"
xian node peers --node-url "$RPC"
xian node health --node-url "$RPC" --expect-chain-id "$CHAIN_ID"
```

Read `healthy` and `issues`. **Use health for automation.** Status can exit
successfully during an outage. Health exits nonzero for failed checks.
Add `--require-bds` to health for an indexed endpoint. Otherwise the index
is informational. These probes are sequential and can cross block boundaries.

Without the CLI, run the [status helper](scripts/node_status.py) from this
folder. It displays the latest height, readiness, peers and signing activity.
Use `--json` for the unmodified `/status` result without additional probes.
The helper is diagnostic and does not enforce the CLI's health policy.

```bash
python3 scripts/node_status.py --rpc "$RPC"
python3 scripts/node_status.py --rpc "$RPC" --json
curl --fail --max-time 5 "$RPC/ready"
```

- No `/health` response means check the listener, process and endpoint first.
  Compare `node_info.network` and `sync_info.latest_block_height` from
  `/status` against the intended network and an independent peer.
- `/ready` checks recent commits and matching application and Rust
  checkpoints. A 503 can occur during catch-up or checkpoint publication.
  Compare successive heights and inspect both processes’ logs before
  restarting. Check peer connectivity, signing service and available voting
  power if the entire network has stopped advancing.
- Check `signing.expected` and `validator_info` before diagnosing signing.
  A replica has no signing duties. A configured signer can be inactive.
  An active validator needs a live session. Health flags a stall after more
  than ten committed heights since the later of its last local precommit
  and `expected_since_height`. Confirm voting and connectivity independently
  before drawing conclusions about penalties. A single validator can have
  zero peers.
- For an index-only gap on a ready node check `/bds_status` via ABCI.
  Preserve the consensus stores. A missing indexed record cannot establish
  that a transaction failed.

## Start a development localnet

Use a POSIX host with Python 3.14, uv and Rust 1.98 or newer. Use
matching sibling checkouts of `xian-cli`, `xian-stack`, `xian-abci`,
`xian-configs`, `xian-contracting`, and `xian-py`. Run from the workspace root
with a fresh home. For an existing localnet skip initialization.
The Python package is `xian-tech-cli` and its command is `xian`.

```bash
uv sync --project xian-cli --frozen
cargo build --locked --release --manifest-path xian-abci/malachite-node/Cargo.toml
uv run --project xian-cli xian network localnet init --home ./malachite-dev
uv run --project xian-cli xian network localnet start --home ./malachite-dev
uv run --project xian-cli xian network localnet status --home ./malachite-dev
uv run --project xian-cli xian network localnet logs --home ./malachite-dev --node 0
```

Check `ready`, `chain_id` and `nodes[].rpc_url`. The default chain is
`xian-malachite-local-1` with four validators at loopback ports 37000,
37003, 37006 and 37009. For concurrent networks choose distinct homes,
`--chain-id` and `--port-offset` at initialization. Use `--nodes 1` for one.
The operator CLI's default port 26657 differs from the localnet ports.

The default `standard` profile is for loopback development. Choose
`--genesis-profile strict` for hybrid accounts, ML-DSA-65 validators and
authenticated peer transport. The `matrict` profile adds the experimental
private pool. Both require paid metering. Keep generated homes, keys and
`founder_account_file` private. Check the committed fee policy when
diagnosing admission. Changing the initializer environment cannot change a
running chain.

Use the same RPC with the CLI client, SDKs or `xian-dashboard --rpc-url`.
Stop a disposable network after testing with
`uv run --project xian-cli xian network localnet stop --home ./malachite-dev`.
Leave a requested running network available and report the RPC and home.

## Prepare and deploy a node

Use matching source builds for rehearsals. Verify that the node supports
`peer-keygen` and that the CLI prepare help lists both peer options below.
For deployment, require an approved release supporting the same commands
and execution policy. Keep historical state with its matching image.

Agree on the exact bytes and SHA-256 of the genesis, the initial validator
roster, private peers, and a signed release with an immutable image digest.
Generate the networking key with `xian-malachite keygen --output network.key`.
A validator uses a separate signing identity. For a strict genesis use
`xian keys validator generate --validator-key-type ml_dsa_65 --out-dir ./private`
for a new local signing key. Compare `validator_public_key_hex` with the
approved roster. Protect the seed file with mode 0600. For a remote signer,
enroll the key on the signer host. Keep the prepared configuration and
stores inside the mounted home without symlinks.

Generate an independent transport seed for each node with
`xian-malachite peer-keygen --output "$PEER_TLS_KEY"`. Exchange only
public peer IDs and `peer_tls_pin` values via an authenticated channel.
Enroll both directions before connecting. For each host, set
`PEER_ROSTER` to a JSON file listing trusted remote peers only. Each
array entry needs `peer_id`, `pin` (64 hex digits) and, for relay access,
`relay` (private IP and port). Keep the transport seed private and
separate from networking and signing seeds.

```bash
xian node malachite prepare --home "$NODE_HOME" --moniker "$MONIKER" \
  --genesis "$GENESIS" --genesis-sha256 "$GENESIS_SHA256" \
  --private-ip "$PRIVATE_IP" --network-key "$NETWORK_KEY" \
  --peer-tls-key "$PEER_TLS_KEY" --peer-roster "$PEER_ROSTER" \
  --peer "$CONSENSUS_PEER" --relay-peer "$TRANSACTION_PEER"
```

For a new profiled host, add `--metrics` to the preparation command.
Select the [deployment profile](https://github.com/xian-technology/xian-deploy/blob/main/roles/xian_malachite/PROFILES.md)
in inventory. Choose `validator` for a signer, `rpc` for a serving replica,
`archive` for full history or `indexer` for a BDS replica. Pin both
`node.json` and `app/config/xian.toml` digests. Restrict consensus and app
metrics (26660 and 9108) to private monitoring.

Use a new home path. The private IP must be RFC 1918. Supply the consensus
peer as a multiaddress and the relay peer as `IP:port`. Compare the returned
chain ID, genesis digest, peer ID, `peer_tls_pin`, `config_sha256` and validator address with the
approved inventory. The role also checks the signed manifest digest, workflow identity
and issuer.

This prepares a replica. Add `--validator-key ./private/validator.key` for a local validator or
`--remote-signer-public-key` for a separately enrolled signer. Transfer the
home privately and use the matching `xian-deploy` inventory and playbooks.
Deploy the initial validator group together so it can reach quorum. Use the
native `health.yml`, `status.yml`, and `restart.yml` playbooks for remote
operations. Keep RPC loopback-bound on validators and use a replica for
application traffic. Keep each active validator's private key, signing journal,
and consensus state together and run one signer per validator.

For an existing network use the [reviewed peer rollout](https://github.com/xian-technology/xian-deploy/blob/main/docs/PEER_ROSTER.md).
Its planner takes the whole roster including the target, with `ip` and a
boolean `relay`. The preparation roster above has a different shape. Review
and independently approve the candidate digest. Use `playbooks/peer-roster.yml`
one host at a time with the quorum check. Peer trust and voting membership
are separate.

From `xian-deploy`, bootstrap a new host with `playbooks/bootstrap.yml`
before `playbooks/deploy.yml`. Docker Compose is the default. For
[rootless Podman](https://github.com/xian-technology/xian-deploy/blob/main/docs/OPERATIONS.md#rootless-podman)
set `xian_container_runtime: podman` in the inventory before the bootstrap. The
optional services of a localnet use Podman with `XIAN_CONTAINER_RUNTIME=podman`.
Use `upgrade.yml` for an approved configuration or digest and `restart.yml`
for the installed one. Check readiness between hosts. On Linux validators
verify `chronyc tracking` and `chronyc sources -v`. The role requires external
synchronization and estimated clock error at most 250 ms.

## State and recovery

- Inspect the [generated genesis](references/genesis-template.md) and its
  committed execution policy before provisioning.
- Prepare a replica from verified certified replay or a certified snapshot.
  Keep an archival source for older blocks and receipts. See the [native
  recovery runbook](https://docs.xian.technology/node/recovery-plans).
- Restore a snapshot into a stopped, prepared replica. Verify chain identity,
  archive SHA-256, height, block hash and application hash through a trusted
  channel. The archive excludes signing keys, WAL and signing journal.
- For a local validator restart preserve both stores, network key, validator
  key, WAL and journal together. Fresh same-key snapshot recovery requires
  the original remote signer and authoritative journal, the original
  network key and a certified height covering all signed heights. Stop the
  old instance and signer forward first. If signing history is lost, retire
  the key and follow governance recovery. Never initialize over the old home.
- Configure `[bds].rpc_url` in the application `config/xian.toml` to index
  committed history from the authorized node. Use the BDS skill for index
  maintenance. BDS is independent of consensus recovery.

### Verify a certified snapshot

For export use a stopped non-signing source at height H and a separate
stopped archival witness with the certified successor at H+1. Use
`xian snapshot export` with `--witness-home` or transfer a witness file
created by `xian snapshot witness`. For scheduled catalogs, `snapshot publish`
rehearses installation before rotating entries.

Use the authenticated checkpoint values and a fresh, stopped replica.
[Verification](https://github.com/xian-technology/xian-cli/blob/main/docs/SNAPSHOTS.md)
rehearses installation in temporary storage.

```bash
xian snapshot verify --home "$REPLICA" --archive "$ARCHIVE" \
  --chain-id "$CHAIN_ID" --height "$HEIGHT" --block-hash "$BLOCK_HASH" \
  --app-hash "$APP_HASH" --sha256 "$ARCHIVE_SHA256"
```

Only for an approved installation, use `xian snapshot restore` with the same
inputs. Provision required state patches, start the replica and verify
health and finalized hashes against an independent node.

### Inspect storage and plan retention

Use a prepared node home, separate from a localnet's top-level directory.
Measure growth with two samples from the same paths taken over time.

```bash
xian node storage --home "$NODE_HOME" > first.json
# After a representative interval
xian node storage --home "$NODE_HOME" --previous first.json
```

Archive retention is the default. Before any pruning, verify an independent
archive covers blocks and receipts needed for recovery, evidence and BDS.
For a **stopped non-signing replica**, inspect the store first. Before each
preview or apply, launch a fresh application in a separate terminal with
`xian-abci --malachite-home "$NODE_HOME/app" --socket "$SOCKET"` using the
private `abci_addr` from `node.json`. The app exits on disconnect.

```bash
xian node inspect --home "$NODE_HOME"
# Start the application on the configured socket before this preview
xian node prune --home "$NODE_HOME" --retain-from "$HEIGHT" --dry-run
```

Review the proposed cutoff before any approved change. The
[maintenance procedure](https://github.com/xian-technology/xian-cli/blob/main/docs/LIFECYCLE_CONTRACT.md#retention-and-manual-pruning)
uses `--archive-confirmed` to apply and requires another inspection before restart.

## Validation and references

From `xian-stack`, `make localnet-e2e` runs the core five-validator suite.
Use `make localnet-e2e LOCALNET_E2E_SUITE=full` for the full native suite.

- [Localnet guide](https://docs.xian.technology/node/malachite-localnet)
- [Native deployment role](https://github.com/xian-technology/xian-deploy/tree/main/roles/xian_malachite)
