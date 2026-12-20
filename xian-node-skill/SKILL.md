---
name: xian-node
description: Run and diagnose native Xian Malachite localnets, prepare and deploy validators or replicas, verify readiness and recover certified state using xian-tech-cli, xian-stack and xian-deploy.
---

# Xian Node Skill

Use `xian network localnet` for development and `xian node malachite prepare`
for private operator deployments. The Rust node orders and certifies blocks.
A separate Xian application process executes transactions and serves application
queries over its Unix socket. SDKs use the node's RPC.

The `mainnet` manifest in `xian-configs` is a draft launch rehearsal. Keep
examples on loopback or use a private inventory approved by its operators.

## Diagnose an existing node first

Use the reported RPC URL. From this skill folder the bundled
[status helper](scripts/node_status.py) shows sync, readiness, peer count and
signing telemetry. A replica has no signing duties. A local or remote signer
can be inactive outside the current validator set. Use `--json` for the
unmodified `/status` result without additional probes.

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
- For an index-only gap on a ready node check `/bds_status` via ABCI.
  Preserve the consensus stores. A missing indexed record cannot establish
  that a transaction failed.

## Start a development localnet

Use matching sibling checkouts of `xian-cli`, `xian-stack`, `xian-abci`,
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

The default localnet creates four validators. Its first RPC is normally
`http://127.0.0.1:37000`. Use the reported RPC URL rather than assuming a port
when `--port-offset` was supplied. Use `--nodes 1` for an isolated development
node. At initialization, `--genesis-profile strict` enables hybrid accounts
and ML-DSA-65 validator keys. The `matrict` profile also enables the experimental
private pool. Keep generated keys and homes out of version control.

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

Run `playbooks/deploy.yml` from `xian-deploy` for initial deployment.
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
- For a stopped replica, use the native `prune-history` operation from the
  recovery runbook. Preserve history required to verify evidence and rebuild
  indexes.

## Validation and references

From `xian-stack`, `make localnet-e2e` runs the core five-validator suite.
Use `make localnet-e2e LOCALNET_E2E_SUITE=full` for the full native suite.

- [Localnet guide](https://docs.xian.technology/node/malachite-localnet)
- [Native deployment role](https://github.com/xian-technology/xian-deploy/tree/main/roles/xian_malachite)
