---
name: xian-governance
description: Work with Xian's current validator governance and operator lifecycle. Use when changing membership flows, delegation behavior, governance/state-patch actions, evidence handling, or native localnet governance validation.
---

# Xian Governance Skill

Use this skill for the current Xian validator-governance and operator surface.

## Core Split

Treat governance work as a split responsibility:

- `xian-cli` is the human-facing operator control plane
- `xian-stack` is the runtime/backend and localnet harness layer
- on-chain validator/governance contracts define the actual policy and state

Do not collapse these into one concern when diagnosing issues. A broken operator
flow, a broken backend harness, and a broken contract policy are different
problems.

## When To Use This Skill

Use this skill when work touches any of these areas:

- validator membership add/remove/re-register flows
- delegation, undelegation, unbonding, and claim behavior
- governance proposal and voting lifecycle
- governance state-patch approval, scheduling, and activation
- `auto_top_n` or validator selection policy
- hybrid approval gating
- jailing, unjailing, slashing, or evidence submission
- localnet governance validation in `xian-stack`
- operator lifecycle UX in `xian-cli`

## Operator Control Plane

Use `xian network localnet` for development and `xian node malachite prepare`
for private deployments. Use the corresponding `xian-deploy` playbooks for
remote status, health, and rolling operations. Follow the [node skill](../xian-node-skill/SKILL.md)
and the [validator operations runbook](https://docs.xian.technology/node/validator-operations-runbook).

Check the rendered home, the node's `/ready` endpoint, and the trusted chain
ID before sending operator transactions. Keep validator signing material and
its durable journal together. For a stopped validator or a signer move,
follow the [native recovery procedure](https://docs.xian.technology/node/recovery-plans#malachite-validator-signing-and-recovery).

## Contract Surface

On-chain policy lives in the `xian-configs` system contracts:

- `validators`: membership, bonding and votes. Proposals go through
  `propose_vote(type_of_vote, arg)`, `vote(...)` and `expire_vote(...)`.
  Vote types are `add_member`, `remove_member`, `jail_member`,
  `unjail_member`, `slash_member`, `set_member_power`,
  `change_registration_fee`, `chi_cost_change`, `change_types`,
  `update_policy`, `reward_change`, `dao_payout` and `topic_vote`.
  Operators use `register`, `update_registration`, `announce_leave`, `leave`,
  `bond_self`/`unbond_self`, `delegate`/`undelegate`, `claim_rewards` and
  `claim_unbond`; reads include `get_active_validators`, `get_validator`,
  `get_policy_config`, `get_pending_candidates`, `get_delegation` and
  `get_pending_rewards`.
- `governance`: state patches and governed contract calls
  (`propose_state_patch`, `propose_contract_call`, `vote`, `get_patch`,
  `is_patch_approved`).
- `rewards`, `chi_cost`, `dao`: reward split, chi price and DAO treasury,
  changed only through `validators` votes.

Neither contract code nor a governed state patch can change the protected
`__execution_policy` record. The fee policy (`__fee_policy`: fee mode and chi
caps) is set in genesis and is outside every contract's writable namespace.

Governed fee-policy changes must preserve a valid canonical `__fee_policy` object. The experimental native XIAN payment pool is bound at genesis. A generic state patch cannot install it or revive the retired verifier.

## Implementation Guidance

- keep `xian-cli` as the operator-facing source of truth
- keep `xian-stack` scripts/backend machine-facing and deterministic
- when changing validator policy, verify both contract semantics and runner
  expectations
- V2 reward-split proposals require four nonnegative numbers whose exact sum
  is one. For generic Python SDK arguments use values such as
  `[Decimal("0.7"), 0, 0, Decimal("0.3")]` with `from decimal import Decimal`.
  A generic JSON tool must encode each decimal as a `__fixed__` wrapper.
- fee rewards conserve value: the reward split applies to the execution fee;
  shares are truncated `ContractingDecimal` amounts that never exceed that
  fee. Half the supplied but unused chi is also charged (rounded down) and
  burned in addition to the governed burn share and truncation dust. A paid
  receipt's `chi_used` includes that unused-chi charge
- delegator rewards are lazy (reward per share): a paid transaction credits
  each active validator's pool (`delegator_pool_reward`, recipient
  `validators`) and `reward_per_share`; delegators are paid by
  `claim_rewards` or on any delegation change. Delegations are pool shares
  (a slash lowers the pool), and a validator exit leaves them in place
- the minimum self/total bond gates `add_member` in every selection mode, and
  `max_active_set_churn` caps all newcomers per rebalance (filling empty seats
  included); mainnet starts in `manual` mode
- active validators and registered candidates share a fixed pool of at most
  64 accounts, and `max_validators` accepts 1–64. An exited account must pay
  for a fresh registration before returning, even after lifting a downtime jail
- newcomers add at most `max_new_power_bps` of the power per automatic
  rebalance (`add_member` is not capped)
- Malachite verifies included duplicate-vote evidence. Use operational
  monitoring and governance for prolonged downtime on native chains.
- when changing governance state patches, validate proposal approval,
  scheduling, activation and the resulting state
- when changing evidence handling, exercise the resulting validator state

## Validation

From `xian-stack`, run the full native five-validator suite for changes to
validator membership, governance, and state patches:

```bash
make localnet-e2e LOCALNET_E2E_SUITE=full
```

Run `make release-safety` for repository checks plus the native release suite.
Review phase reports under `.artifacts/localnet-e2e/<run-id>/`. The generated
network and its keys are disposable and must stay private. Use the exported
public proof when sharing results.

Use the [historical CometBFT playbooks](https://github.com/xian-technology/xian-deploy/tree/main/playbooks/archive/cometbft)
only for archived deployments that were provisioned with that engine.
