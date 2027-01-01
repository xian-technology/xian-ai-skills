# xian-ai-skills

[![CI](https://github.com/xian-technology/xian-ai-skills/actions/workflows/validate.yml/badge.svg)](https://github.com/xian-technology/xian-ai-skills/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

`xian-ai-skills` teaches coding agents such as Claude Code and Codex how to work with Xian.
Each skill is a folder of instructions for one job: writing contracts, using the SDK,
running a node, trading on the DEX and more.

Copy the skills you need. The agent then follows current Xian workflows instead of guessing
from outdated examples.

## Overview

| Skill | Use it to |
| --- | --- |
| [`xian-hub-skill`](xian-hub-skill/) | find an existing Xian Hub package, inspect its dependencies and verify pinned sources or a complete release |
| [`xian-sdk-skill`](xian-sdk-skill/) | build applications on Xian with the current Python SDK (`xian-tech-py`): helper clients, tx submission, chi estimation, source deploy, indexed reads |
| [`xian-node-skill`](xian-node-skill/) | run native Malachite localnets, prepare and deploy validators and replicas, and verify readiness and recovery |
| [`xian-dex-skill`](xian-dex-skill/) | work with the current Xian DEX: quote through `con_dex`, single-pair flows via `con_dex_helper`, LP-token-backed liquidity, indexed event reads |
| [`xian-nft-skill`](xian-nft-skill/) | mint pixel art from image files or programs into XSC-0005 collections, inspect tokens, and list or buy them |
| [`xian-bds-skill`](xian-bds-skill/) | check BDS and PostGraphile availability, query indexed history and DEX markets, and recover the index |
| [`xian-wallet-skill`](xian-wallet-skill/) | work with current browser and mobile wallets: provider approvals, wallet-owned swaps, activity, WalletConnect, network settings, and private payments |
| [`xian-wallet-cli-skill`](xian-wallet-cli-skill/) | use the terminal wallet, route exact approvals, enforce agent grants, and recover receipts |
| [`xian-contract-skill`](xian-contract-skill/) | write valid Xian smart contracts from a product spec: restricted contract source, storage/events/time/numeric patterns, local tests, and source deploy snippets |
| [`xian-governance-skill`](xian-governance-skill/) | work with validator membership, delegation, state patches, evidence, and native governance validation |
| [`xian-release-skill`](xian-release-skill/) | prepare, validate, publish, verify and recover Xian releases with immutable source pins, dependency updates and image-build handoffs |

```mermaid
flowchart LR
  User["You"] --> Copy["Copy a skill folder"]
  Copy --> Agent["Agent's skills directory"]
  Agent --> Skill["SKILL.md"]
  Skill --> References["references/"]
  References --> XianRepos["Current Xian repos and packages"]
  Agent --> Work["Work on Xian"]
```

## Quick Start

Copy the folders you want into the skills directory of your agent. For Claude Code that is
`~/.claude/skills/`:

```bash
git clone https://github.com/xian-technology/xian-ai-skills.git
cd xian-ai-skills
cp -r xian-contract-skill xian-sdk-skill ~/.claude/skills/
```

To copy all of them:

```bash
cp -r xian-*-skill /path/to/agent/skills/
```

Each folder works on its own. Pick by the work the agent should do:

- a swap quote: the DEX skill
- an approval in a terminal: the wallet CLI skill
- a browser extension or mobile review screen: the wallet skill
- a Python integration: the SDK skill
- code that runs on chain: the contract skill

## What Is in a Skill

- `SKILL.md` — the entrypoint the agent reads
- `references/` — supporting docs and snippets, linked from the entrypoint

The [node skill](xian-node-skill/SKILL.md) also has a read-only status helper.
It reports `Unknown` when a readiness or peer response is cut short, so you can still
see the node's height and signing status. For automation, use `xian node health`
with the expected chain ID, and add `--require-bds` when
the caller depends on verified indexed history. Use `xian-malachite keygen` for networking
keys and `xian keys validator generate` for a separate local signing key. Keep private
seeds out of prompts and command-line arguments.

## Principles

- **Current workflows only.** Skills follow the current package names (`xian-tech-py`,
  `xian-tech-cli`), contract patterns (`con_*` names, `LogEvent`, XSC001) and operator tools
  (manifests, prepared homes, BDS snapshots).
- **`uv` for Python.** Examples use `uv sync`, `uv run`, `uv add` or `uv tool install`, never
  Poetry, Pipenv or a hand-made virtualenv.
- **Explicit CLI calls.** Installed tools are called as `xian`. From source it is
  `uv run --project /path/to/xian-cli xian ...`.
- **No public network defaults.** The draft mainnet manifest is for launch planning. It is
  no permission to put public RPC addresses, public chain IDs or approved mainnet proving
  artifacts into examples.
- **One skill per job.** An agent that works on the DEX needs no governance context.
- **Copied, not installed.** A skill has no global state and loads only where you put it.
- **Link, do not duplicate.** Skills point at repos and packages instead of copying code
  that goes stale.

## Key Directories

- `xian-*-skill/` — the skills, one folder each
- `tests/` — checks of the skills, their links and their examples

## Validation

```bash
uv run --script tests/check_skills.py
python3 -m unittest discover -s tests
```

The first command checks metadata, prompt names, the table above, links inside each folder,
and the syntax of Python and shell examples. The second tests operator commands, node
diagnostics and index readiness. CI runs both.

Neither can confirm that an SDK call, a contract or a transaction works. Check a changed
workflow against the repo that owns it.

## Related Docs

- [AGENTS.md](AGENTS.md) — guidance for AI agents and contributors
- [`xian-ai-guides`](https://github.com/xian-technology/xian-ai-guides) — context files for any LLM
- [`xian-mcp-server`](https://github.com/xian-technology/xian-mcp-server) — tools for AI assistants
- [Documentation](https://docs.xian.technology) — the full Xian docs
- Packages the skills use: [`xian-tech-py`](https://pypi.org/project/xian-tech-py/),
  [`xian-tech-cli`](https://pypi.org/project/xian-tech-cli/) and
  [`xian-tech-nft`](https://pypi.org/project/xian-tech-nft/)

## License

MIT, see [LICENSE](LICENSE).
