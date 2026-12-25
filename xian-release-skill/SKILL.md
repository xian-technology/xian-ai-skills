---
name: xian-release-skill
description: Plan, validate, publish or recover Xian PyPI, npm, GitHub and container releases across sibling repositories. Use for tag selection, dependency pins, partial publication and image handoff.
---

# Xian Release Skill

Start with `xian-meta/docs/WORKSPACE.md`, `workspace-repos.json`,
`docs/REPO_CONVENTIONS.md`, and `docs/CHANGE_WORKFLOW.md`, then each edited
repo's `AGENTS.md` and `README.md`. Work in each sibling checkout separately.
Keep local defaults and draft network status intact. Include the exempt
`xian-intentkit` fork only for explicitly requested fork work.

## Discover and freeze the train

For an assessment, report proposed versions, source SHAs, dependencies,
destinations and blockers. Stop before changing metadata, pushing tags or
dispatching workflows. From `xian-stack`, inspect the local inputs first.

```bash
python3 scripts/release_orchestrator.py plan --no-fetch
python3 scripts/release_manifest.py --manifest release-manifest.json validate
```

Label a local plan as provisional. Plain `plan` fetches origin and tags
across the configured repos. Refresh before publishing. The default stable
plan can promote prereleases. Put global options before the subcommand,
for example `python3 scripts/release_orchestrator.py --skip-unit xian-stack
plan --no-fetch`. The selection excludes only the named units. Skipping a
provider can also change the dependent plans. Recheck the entire result.

The orchestrator plans the core packages in release order. Plain `plan` also
lists the independently released apps and the websites. Every unit, its tag,
workflow and registries come from `xian-meta/release-units.json`. For each one it shows
unreleased changes, outdated version ranges and the packages that must be live
first. It never tags an app. Confirm publishing destinations in each workflow.
Private packages and source-only crates may deliberately have no registry
release.

A request to release everything covers the core packages and every listed app.
The exempt `xian-intentkit` fork stays out.

Record the intended units, versions, immutable source SHAs, dependency edges,
tag names and publishing destinations in the release record. Track
per-destination completion and workflow URLs there as work proceeds. This lets
a resumed run distinguish planned, tagged, published and failed units without
creating another version for work already released.

The entries under `Unreleased` in each package's `CHANGELOG.md` set the version
and become the release notes. Compare them with the public changes since the
matching unit tag, and correct the entries instead of the version. `plan` names
packages without an entry, and `prepare` refuses them. The headings are in
`xian-meta/docs/REPO_CONVENTIONS.md#changelog`. Check package-specific
tag prefixes; the greatest semver tag in a multi-package or historical repo
need not be the current release line. Avoid `--force-all` when resuming a train.

Resolve every sibling build/test checkout in release workflows, including refs
outside `release-manifest.json`, and compare it with the frozen train. Main CI
may replace pinned refs with matching branches: green main does not validate a
release using older sibling fixtures. Validate the pinned release input set
when it differs from the set already tested; repair stale refs before tagging.

Before pushing tags, inspect build matrices, toolchains, registry credentials/
trusted-publisher setup and available disk. Verify questionable runner labels
against current GitHub runner documentation; ordinary main CI may not exercise
all release platforms. See [recovery and handoff](references/recovery-and-handoff.md)
when a platform or publishing step fails.

## Prepare, validate, then tag

Use the same channel and unit selection for each phase. Confirm the
installed orchestrator lists `prepare`, `rehearse` and `verify` before proceeding.
Stop if it can create untested commits while tagging.

1. With approval for local preparation, run
   `python3 scripts/release_orchestrator.py prepare` from `xian-stack`.
   Inspect the local commits in the printed order. Check sibling pins and
   consumer locks, including DEX automation even though it receives no tag.
   Review the two Rust wheel locks and checksums for the final contracting
   SHA. Check any independently released packages separately.
2. Validate each affected repo and push only approved preparation changes.
3. Run `python3 scripts/release_orchestrator.py rehearse`. It runs the release
   workflows of the stack, ABCI and contracting on the pushed commits without
   publishing. The stack takes hours. Run it again to see each state and to
   restart failed ones. Fix a failure on `main` and rehearse the new commit.
4. Wait for validation on the **exact commit to be tagged**. Rerun the
   plan and run `python3 scripts/release_orchestrator.py verify`. Require
   clean `main` matching `origin/main`. A changed provider SHA requires
   new downstream pins and checks.
5. Recheck the selected plan against the ledger. Apply only ready units using
   the orchestrator's supported selection controls (currently `--skip-unit`).
   All metadata synchronization for those units must already be a no-op;
   otherwise prepare the changes and validate their new SHA before tagging.
6. Record tag SHAs and publishing workflow URLs. A pushed tag starts a release;
   it does not prove that its packages were published.

Inspect checks when needed:

```bash
gh api --paginate "repos/xian-technology/$REPO/commits/$SHA/check-runs?per_page=100"
gh run list --repo "xian-technology/$REPO" --commit "$SHA" --limit 30
```

Do not move an existing release tag to repair CI; GitHub refuses it. Fix the
relevant cause and use an immutable-tag backfill when supported; see the recovery
reference. Restarting the failed jobs of a release keeps what is published and
adds what is missing.

## Publish in dependency order

Follow the order that `plan` prints. Independent ready units can run
concurrently. A consumer waits until its providers are live on PyPI or npm; a
pushed tag is not enough. For example, the DEX release installs from PyPI and
fails while contracting is still building. A compiler release is not complete
when npm succeeds but its Python wheel publication fails.

`apply` does this for the core packages. It tags a unit once everything it
installs is live, and it runs for hours, so start it in the background. When a
release workflow fails, it stops and prints the run. Fix the cause and run
`apply` again to continue. Order the apps yourself, as `plan` prints them.

The stack is the last core release. Bump and tag `xian-dex-automation` after
it, because the stack pins that repo's commit. Release `xian-deploy` after the
stack as well.

After the packages are live, move the apps and websites to them:

```bash
python3 scripts/release_orchestrator.py align
```

`align` edits version ranges and lockfiles and commits nothing. Run each repo's
own checks and update its pinned checkout revisions. Set the version that `plan`
names, run `python3 ../xian-meta/scripts/changelog.py release X.Y.Z` in the repo,
then commit. Tests that name
a VM or compiler revision can need the new value.

| Repo or unit | Publishing surface |
| --- | --- |
| Contracting accounts/runtime-types/compiler-core/VM/root | Separate PyPI packages and tag prefixes; compiler also publishes npm |
| Contracting WebAssembly VM | `vm-wasm-v<VERSION>` publishes `@xian-tech/vm` to npm separately |
| Terminal wallet | `xian-wallet-cli` uses `v<VERSION>` for `xian-tech-wallet-cli` on PyPI |
| Python SDK, ABCI, CLI, linter | PyPI and GitHub releases |
| JS SDK | Coordinated `@xian-tech/*` npm packages and GitHub release |
| Browser wallet | `@xian-tech/wallet-core` npm package and extension assets |
| Mobile, Xian Hub, DEX, automation, MCP server | Their existing GitHub release assets; inspect workflows for precise formats |
| Python client of the NFT site | `client-v<VERSION>` in `xian-nft` publishes `xian-tech-nft` to PyPI |
| Bridge, deploy, Telegram bot | GitHub release without assets |
| Stack | Container images and release evidence; run last |

For the WebAssembly VM, verify a published, non-draft `vm-core-v<VERSION>`
GitHub release first. Its package sources must agree with the WASM source
except for the npm subtree and Markdown. From `xian-contracting` with
`VERSION` set to the bare package version and `SHA` to the proposed commit,
reproduce the release workflow's comparison.

```bash
git diff --exit-code "vm-core-v$VERSION" "$SHA" -- packages ':!packages/xian-vm-core/npm' ':!**/*.md'
```

Check whether a native VM bump suggested by the planner comes solely from
the npm subtree. Resolve that scope before tagging either unit.

## Keep pins coherent

- `prepare` raises both limits of every Xian range in the core repos, and
  `align` does the same for apps and websites. Regenerate locks for changed
  sibling metadata. Check repos outside both, such as the skills workflow.
- Check the SDK’s compile, eth, hd and hybrid extras independently. Do not let a sibling checkout hide a missing registry dependency.
- Resolve release manifests and workflow checkouts to immutable **released
  source** commits. A later infrastructure-only fix on `main` need not change
  the source used for an existing tag. Do not blindly replace pins with latest
  `main` during recovery.
- After the relevant registry release works, remove temporary source overrides
  only where they were a bridge to that release; refresh locks and standalone
  tests, README instructions and Docker references together. Preserve deliberate
  historical pins, especially migration tooling, and the exempt fork.
- Check the signed stack recipe against the selected `xian-abci` commit,
  including the Malachite version and Cargo lock digest. Compare the selected
  build’s `xian_vm_core.runtime_info("xian_vm_v2")` with the intended execution,
  transaction admission, compiler and gas revisions. Preserve the matching
  runtime for historical state.
- GitHub actions are pinned to the commits in `xian-meta/action-pins.json`. To
  move them, run `python3 ../xian-meta/scripts/action_pins.py update` and `sync`
  before the train, never for one repo by hand.
- Refresh stack component refs and localnet product/CLI pins after the selected
  source commits are final. Review embedded network release manifests and the
  release hygiene in `MAINNET_LAUNCH_PLAN.md`; updating pins does not authorize
  a public-network launch or changing local defaults.

## Verify and hand off

Check publishing workflow results and actual destinations: PyPI version JSON
and distributions, npm version metadata/dist-tags, or GitHub asset names and
checksums as appropriate. Smoke-test an affected standalone install without
sibling or temporary source overrides, including the relevant extras. Report
partial publication precisely rather than calling the whole release complete.

Resolve the stack's final source manifest, validate its exact tag commit, and
trigger its image release last. For a completed release, verify the signed
`release-manifest.json` against the approved Malachite recipe. Match
`image-release.json` to the published repository, digest and platform
digests. Verify the image signature and asset Sigstore bundles against
the trusted workflow identity and issuer. Check reproducibility and the
GitHub release separately from image publication.

When the user asks for a build-only handoff, look up the new workflow URL once, give it to them, and do not poll/watch its
jobs. Do not invent an image digest before publication. Record the pending
handoff and any investigation checkpoint needed for later work; see
[recovery and handoff](references/recovery-and-handoff.md).

Every release workflow takes its notes from the section of the version in
`CHANGELOG.md` and stops before publishing when there is none.

A repo without a release workflow needs a supported release path before
tagging, or explicit user authorization for a manual exception. Do not
normalize IntentKit's upstream `0.0.0` version: its fork release flow injects
release metadata independently.
