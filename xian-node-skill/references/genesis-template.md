# Inspecting Generated Genesis

Generate a fresh development genesis using `xian network localnet init`.
For an operator network use the exact genesis bytes and SHA-256 independently
approved by its operators. `xian network package-operator-bundle` exports
those bytes and the release recipe for a Malachite manifest. The draft mainnet
bundle is only a rehearsal input.

| Field | What to verify |
| --- | --- |
| `chain_id`, `genesis_time`, `initial_height` | All operators use the agreed network identity, time and starting height. |
| `validators` | Validator identities and voting power agree with the committed membership and validator suite. Each operator keeps its own private signing key and state. |
| `abci_genesis` | The generated application state, including the system contracts, allocation and committed execution and fee policies. |
| `abci_genesis.hash` | The computed root of the generated application state. |

Check `__execution_policy` against the selected runtime. In the generated
application records, verify `__fee_policy` and `__chi_minimums` independently.
A fresh default development genesis uses paid metering, a 200,000 chi
transaction cap and a 3,000,000 chi block cap. The minimum starts at 250 chi
or one chi per started 16 signed bytes, whichever is greater. Verify current
settings separately on an established chain where governance may have changed them.

Use the exact file bytes for every node. The digest of the genesis file and
the root of the application state are different checks. Do not edit the
serialized state by hand. Generate and review new genesis bytes if the scope,
allocations, policy or initial validators change before launch.

Each participant uses `xian node malachite prepare --genesis ...
--genesis-sha256 ...` and verifies the resulting configuration with
`xian-malachite --config "$NODE_HOME/node.json" check-config`. Each node has a
separate networking identity. Quorum requires more than two-thirds of the
initial voting power.

[Fresh network preparation](https://docs.xian.technology/node/#fresh-malachite-network)
