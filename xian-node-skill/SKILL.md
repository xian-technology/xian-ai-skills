---
name: xian-node
description: Operate native Malachite Xian chains with xian-tech-cli, xian-stack, and xian-deploy. Use for development localnets, validator and replica preparation, trusted deployment, readiness, and certified recovery.
---

# Xian Node Skill

Use `xian network localnet` for development and `xian node malachite prepare`
for private operator deployments. The Rust node orders and certifies blocks.
A separate Xian application process executes transactions and serves application
queries over its Unix socket. SDKs use the node's Comet-compatible RPC.

The `mainnet` manifest in `xian-configs` is a draft launch rehearsal. Keep
examples on loopback or use a private inventory approved by its operators.

## Start a development localnet

Use matching sibling checkouts of `xian-cli`, `xian-stack`, `xian-abci`,
`xian-configs`, `xian-contracting`, and `xian-py`. Run from the workspace root.
The Python package is `xian-tech-cli` and its command is `xian`.

```bash
uv sync --project xian-cli --frozen
cargo build --locked --release --manifest-path xian-abci/malachite-node/Cargo.toml
uv run --project xian-cli xian network localnet init --home ./malachite-dev
uv run --project xian-cli xian network localnet start --home ./malachite-dev
uv run --project xian-cli xian network localnet status --home ./malachite-dev
uv run --project xian-cli xian network localnet logs --home ./malachite-dev --node 0
uv run --project xian-cli xian network localnet stop --home ./malachite-dev
```

The default localnet creates four validators. Its first RPC is normally
`http://127.0.0.1:37000`. Use the reported RPC URL rather than assuming a port
when `--port-offset` was supplied. Use `--nodes 1` for an isolated development
node. At initialization, `--genesis-profile strict` enables hybrid accounts
and ML-DSA-65 validator keys. The `matrict` profile also enables the experimental
private pool. Keep generated keys and homes out of version control.

Use `/status` to check chain ID and height and `/ready` to check recent
commit progress and agreement between the application and Rust checkpoints.
Use the same RPC with the CLI client, SDKs, or `xian-dashboard --rpc-url`.

## Prepare and deploy a node

Agree on the exact bytes and SHA-256 of the genesis, the initial validator
roster, private peers, and a signed release with an immutable image digest.
Generate the networking key with `xian-malachite keygen --output network.key`.
A validator uses a separate signing identity. For a strict genesis use
`xian-malachite keygen --suite ml_dsa_65 --output validator.key` for local
signing, or enroll a remote signer on its own host.

```bash
xian node malachite prepare --home "$NODE_HOME" --moniker "$MONIKER" \
  --genesis "$GENESIS" --genesis-sha256 "$GENESIS_SHA256" \
  --private-ip "$PRIVATE_IP" --network-key "$NETWORK_KEY" \
  --peer "$CONSENSUS_PEER" --relay-peer "$TRANSACTION_PEER"
```

This prepares a replica. Add `--validator-key` for a local validator or
`--remote-signer-public-key` for a separately enrolled signer. Transfer the
home privately and use the matching `xian-deploy` inventory and playbooks.
Deploy the initial validator group together so it can reach quorum. Use the
native `health.yml`, `status.yml`, and `restart.yml` playbooks for remote
operations. Keep RPC loopback-bound on validators and use a replica for
application traffic. Keep each active validator's private key, signing journal,
and consensus state together and run one signer per validator.

## State and recovery

- Inspect the [generated genesis](references/genesis-template.md) and its
  committed execution policy before provisioning.
- Prepare a replica from verified certified replay or a certified snapshot.
  Keep an archival source for older blocks and receipts. See the [native
  recovery runbook](https://docs.xian.technology/node/recovery-plans).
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
- [Historical CometBFT CLI workflows](https://github.com/xian-technology/xian-cli#historical-cometbft-workflows)
