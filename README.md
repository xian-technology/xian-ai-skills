# xian-ai-skills

`xian-ai-skills` is a collection of AI-agent skills for the
[Xian](https://xian.org) blockchain. Each skill is a self-contained
folder with a `SKILL.md` and supporting references, designed to be
dropped into coding agents (Codex, Claude Code, and similar tools) so
the agent works from current Xian workflows instead of stale
repo-era guidance.

The [node skill](xian-node-skill/SKILL.md) includes a read-only status helper.
For automation use `xian node health` with the expected chain ID. Add
`--require-bds` when the caller depends on verified indexed history.
Use `xian-malachite keygen` for networking keys and `xian keys validator generate`
for a separate local signing key. Keep private seeds out of prompts and
command-line arguments.

## Skill Consumption Flow

```mermaid
flowchart LR
  User["Skill user"] --> Copy["Copy selected skill folder"]
  Copy --> Agent["Coding agent skill directory"]
  Agent --> Skill["SKILL.md entrypoint"]
  Skill --> References["Supporting references"]
  References --> XianRepos["Current Xian repos and packages"]
  Agent --> Work["Xian implementation work"]
```

## Quick Start

Copy the relevant skill folders into your agent's skills directory:

```bash
cp -r xian-hub-skill        /path/to/agent/skills/
cp -r xian-sdk-skill        /path/to/agent/skills/
cp -r xian-node-skill       /path/to/agent/skills/
cp -r xian-dex-skill        /path/to/agent/skills/
cp -r xian-nft-skill        /path/to/agent/skills/
cp -r xian-bds-skill        /path/to/agent/skills/
cp -r xian-wallet-skill     /path/to/agent/skills/
cp -r xian-wallet-cli-skill /path/to/agent/skills/
cp -r xian-contract-skill   /path/to/agent/skills/
cp -r xian-governance-skill /path/to/agent/skills/
cp -r xian-release-skill    /path/to/agent/skills/
```

Each skill's `SKILL.md` is the entrypoint the agent reads. Follow links into `references/` as needed. Each folder works independently.

Choose by the work the agent should perform. For example, use the DEX skill
for a swap quote, the wallet CLI skill for a terminal approval, and the wallet
skill for an extension or mobile review screen. Use the SDK for a Python
integration and the contract skill for code that executes on chain.

## Principles

- **Current workflows only.** Skills track the current package names
  (`xian-tech-py`, `xian-tech-cli`), current contract patterns
  (`con_*` naming, `LogEvent`, current XSC001 shape), and current
  operator surfaces (manifests, prepared homes, BDS snapshots).
- **uv for Python.** Python repos and examples use `uv sync`, `uv run`,
  `uv add`, or `uv tool install`. Do not recommend Poetry, Pipenv, ad hoc
  virtualenv setup, or direct package-manager rewrites in these skills.
- **CLI invocation is explicit.** Installed operator flows use the `xian`
  console command. Local source-tree flows use `uv run --project
  /path/to/xian-cli xian ...`.
- **Launch defaults stay conservative.** Draft mainnet manifests are launch-planning inputs, not permission to add public RPC defaults,
  public chain IDs, or approved mainnet proving artifacts to code examples.
- **One skill per surface.** Splitting by surface keeps prompt
  context tight: an agent doing DEX work does not need governance
  context bleeding in.
- **Drop-in, not auto-loaded.** Each skill is a folder you copy into
  the agent's skills directory. No global state, no installation.
- **References are referenced, not duplicated.** Skills point at
  external repos and PyPI packages instead of inlining code that
  rots.

## Skills

| Skill                                                       | Use it for                                                                                                                                  |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| [`xian-hub-skill`](./xian-hub-skill/)                       | Find an existing Xian Hub package, inspect its dependencies and verify pinned sources or a complete release. |
| [`xian-sdk-skill`](./xian-sdk-skill/)                       | Build applications on Xian with the current Python SDK (`xian-tech-py`): helper clients, tx submission, chi estimation, source deploy, indexed reads. |
| [`xian-node-skill`](./xian-node-skill/)                     | Run native Malachite localnets, prepare and deploy validators and replicas, and verify readiness and recovery. |
| [`xian-dex-skill`](./xian-dex-skill/)                       | Work with the current Xian DEX: quote through `con_dex`, single-pair flows via `con_dex_helper`, LP-token-backed liquidity, indexed event reads. |
| [`xian-nft-skill`](./xian-nft-skill/)                       | Mint pixel art from image files or programs into XSC-0005 collections, inspect tokens, and list or buy them. |
| [`xian-bds-skill`](./xian-bds-skill/)                       | Check BDS and PostGraphile availability, query indexed history and DEX markets, and recover the index. |
| [`xian-wallet-skill`](./xian-wallet-skill/)                 | Work with current browser and mobile wallets: provider approvals, wallet-owned swaps, activity, WalletConnect, network settings, and private payments. |
| [`xian-wallet-cli-skill`](./xian-wallet-cli-skill/) | Use the terminal wallet, route exact approvals, enforce agent grants, and recover receipts. |
| [`xian-contract-skill`](./xian-contract-skill/)             | Write valid Xian smart contracts from a product spec: restricted contract source, storage/events/time/numeric patterns, local tests, and source deploy snippets. |
| [`xian-governance-skill`](./xian-governance-skill/)         | Work with validator membership, delegation, state patches, evidence, and native governance validation. |
| [`xian-release-skill`](./xian-release-skill/)               | Prepare, validate, publish, verify and recover Xian releases with immutable source pins, dependency updates and image-build handoffs. |

## Skill Layout

Each skill folder has an entrypoint and may include supporting files.

- `SKILL.md` — the canonical entrypoint the agent reads.
- `references/` — supporting docs, snippets, and pointers to external
  repos / packages.

## Validation

Run the same checks as CI from this directory.

```bash
uv run --script tests/check_skills.py
python3 -m unittest discover -s tests
```

The first command checks discovery metadata, prompt names, catalog coverage,
links within each standalone folder and Python and shell example syntax.
The second tests operator commands, node diagnostics and index readiness. Verify changed workflows against the owning repositories.
A syntax check cannot confirm an SDK signature, contract admission or a
successful transaction.

## Resources

- [xian.org](https://xian.org)
- [`xian-tech-py` on PyPI](https://pypi.org/project/xian-tech-py/)
- [`xian-tech-cli` on PyPI](https://pypi.org/project/xian-tech-cli/)
- [`xian-tech-nft` on PyPI](https://pypi.org/project/xian-tech-nft/)
- [`xian-technology/xian-py`](https://github.com/xian-technology/xian-py)
- [`xian-technology/xian-cli`](https://github.com/xian-technology/xian-cli)
- [`xian-technology/xian-stack`](https://github.com/xian-technology/xian-stack)
- [`xian-technology/xian-dex`](https://github.com/xian-technology/xian-dex)
- [`xian-technology/xian-contracts`](https://github.com/xian-technology/xian-contracts)
- [`xian-technology/xian-contracting`](https://github.com/xian-technology/xian-contracting)
- [`xian-technology/xian-abci`](https://github.com/xian-technology/xian-abci)

## Related Docs

- [`../xian-ai-guides/README.md`](../xian-ai-guides/README.md) — context files (Contracting reference, BDS GraphQL schema) for general LLM use
- [`../xian-mcp-server/README.md`](../xian-mcp-server/README.md) — MCP server that exposes Xian to AI assistants programmatically

## License

MIT
