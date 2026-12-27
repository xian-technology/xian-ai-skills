---
name: xian-governance
description: Diagnose Xian validator membership, bonding, delegation, penalties, weighted votes, state patches and protocol upgrades. Use for on-chain policy, proposal lifecycle and governance localnet tests.
---

# Xian governance

## Identify the decision

Read the selected chain’s policy and contract state before suggesting a vote.
Use `xian-configs/contracts/` for the reference system contracts, `xian-cli`
for operator commands and `xian-stack` for localnet tests. Keep diagnosis
read-only unless the user authorized a specific action. A proposal records
the proposer’s yes vote and can finalize immediately.

| Decision | Vote | Evidence |
| --- | --- | --- |
| Membership, policy, rewards | `validators.vote(proposal_id, vote)` with `"yes"` or `"no"` | `get_vote`, `get_vote_voter_snapshot`, resulting policy or active set |
| Contract call or patch | `governance.vote(proposal_id, support)` with a boolean | `get_proposal`, then target state or `get_patch(patch_id)` |
| Protocol upgrade or cancellation | `governance.vote(proposal_id, support)` with a boolean | `get_proposal` status after approval, then `/protocol_status` and `/execution_schedule` |

Keep the contract name with each proposal ID. Read the stored weight snapshot,
thresholds, expiry and status. Recomputing from today’s validator count can
give a different result. A governed call executes on approval. For a patch,
check the bundle hash, activation height and applicable delay before voting.
Verify scheduling and read the changed state after the activation block.

## Protocol upgrades

An upgrade changes the execution rules at an agreed height without a new
genesis. Follow [Protocol Upgrades](https://docs.xian.technology/node/upgrading#protocol-upgrades).

- `propose_protocol_upgrade(protocol, components, activation_height, summary,
  uri, emergency)` names a protocol number above the current one and exactly
  eight component revisions. Take them from the approved release. The activation height must
  leave the delay in `governance.metadata`: `min_upgrade_delay_blocks`, or
  `emergency_upgrade_delay_blocks` for an emergency.
- `propose_protocol_cancel(protocol, summary, emergency)` stops an upcoming
  upgrade until `cancel_cutoff_blocks` before its activation height.
- Approval does not prove success. The node checks the change at the end of
  the approving block and sets the proposal status: `scheduled` or `refused`
  for an upgrade, `applied` or `refused` for a cancellation. A cancelled
  upgrade becomes `cancelled`. The refusal reason is only in the node log:
  `protocol proposal {id} refused:`.
- Before voting yes, confirm that validators can install a release that
  supports the protocol in time. `upgrade_required` in `/protocol_status`
  marks a node that cannot run the scheduled protocol. It stops after the
  height before activation with `protocol stop:` and exit status 86. If more
  than a third of the voting power stops, the chain halts until they upgrade.

## Diagnose an inactive validator

1. Check `get_validator(account)`, `get_policy_config()` and `get_active_validators()`.
   Match the registered consensus key to the synchronized signer. ML-DSA-65
   registration binds a dedicated key with proof of possession to the staking
   account. A replacement key requires a successor member.
2. Check both bond minimums, jail status and selection mode. In `manual`,
   `add_member` activates an eligible candidate. In `hybrid` it grants eligibility
   for selection. In `auto_top_n` no such vote is available. For ranked
   selection inspect activation delay, total bond, available seats, churn
   and newcomer power limits. Verify the resulting consensus set.
3. For blocked stake changes or claims, check `pending_slash_count` and
   `validator_penalties.get_pending_slash_job(job_id)`. For an unbond,
   inspect `get_pending_unbond(unbond_id)` before claiming.
4. Check whether more than two thirds of voting power can still commit.
   If quorum is lost, governance cannot execute a recovery vote.

## Operator Control Plane

Use `xian network localnet` for development and `xian node malachite prepare`
for private deployments. Use the corresponding `xian-deploy` playbooks for
remote status, health, and rolling operations. Follow the [validator operations runbook](https://docs.xian.technology/node/validator-operations-runbook).

Verify the rendered home and run
`xian node health --node-url "$RPC" --expect-chain-id "$CHAIN_ID"` before
sending operator transactions. Compare `validator_info`, `signing.expected`,
session state and recent precommits with the active set. An isolated local
observation cannot establish a slashable offense. Keep validator signing material and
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
  An approved `dao_payout` waits seven days in the `dao` contract. Then anyone can
  call `pay(proposal_id)`; until then its voters can call `cancel_payout(proposal_id)`.
  Operators use `register`, `update_registration`, `announce_leave`, `leave`,
  `bond_self`/`unbond_self`, `delegate`/`undelegate`, `claim_rewards` and
  `claim_unbond`; reads include `get_active_validators`, `get_validator`,
  `get_policy_config`, `get_pending_candidates`, `get_delegation` and
  `get_pending_rewards`.
  The registration payment stays as the first part of the self bond. Leaving or
  unregistering turns the whole self bond into a pending unbond. `get_validator`
  shows a genesis bonus as `locked_bonus` until `locked_bonus_until`; it goes to
  `dao` if the validator leaves or is removed before.
- `governance`: state patches, governed contract calls and protocol upgrades
  (`propose_state_patch`, `propose_contract_call`, `propose_protocol_upgrade`,
  `propose_protocol_cancel`, `vote`, `get_patch`, `is_patch_approved`).
- `rewards`, `chi_cost`, `dao`: reward split, chi price and DAO treasury,
  changed only through `validators` votes.

Neither contract code nor a governed state patch can change the protected
`__execution_policy` record. Only the node changes it, by applying an approved
protocol upgrade or cancellation. The fee policy (`__fee_policy`: fee mode and chi
caps) is set in genesis and is outside every contract's writable namespace.

Governed changes to `__fee_policy` must include the fee mode and both
caps. The separate `__chi_minimums` record requires both positive integers
`min_tx_chi` and `bytes_per_chi` (fresh defaults 250 and 16). A smaller
`bytes_per_chi` raises the minimum for a given signed size. Check the
largest account transition against its budget. The minimum must fit the
effective transaction cap. Bundle related changes together and verify the
new settings from the block after activation.

The experimental native XIAN payment pool is bound at genesis. A generic state patch cannot install it or revive the retired verifier.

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
- `max_active_set_churn` caps newcomers per rebalance including empty seats.
  The draft mainnet rehearsal starts in `manual` mode
- active validators and registered candidates share a fixed pool of at most
  64 accounts, and `max_validators` accepts 1–64. An exited account must pay
  for a fresh registration before returning, even after lifting a downtime jail
- newcomers add at most `max_new_power_bps` of the power per selection
  epoch in automatic selection. Manual activation bypasses that budget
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

It includes a governed protocol upgrade. To run only that phase, use
`LOCALNET_E2E_SUITE=upgrade`.

Run `make release-safety` for repository checks plus the native release suite.
Review phase reports under `.artifacts/localnet-e2e/<run-id>/`. The generated
network and its keys are disposable and must stay private. Use the exported
public proof when sharing results.
