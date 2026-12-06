---
name: xian-wallet
description: Work with Xian's current browser and mobile wallets. Use when implementing wallet UX, provider approvals, network settings, watched assets, contract-call flows, or private payment recovery.
---

# Xian Wallet Skill

Use this skill for the browser and mobile wallets. For localnet terminal
transfers and headless submission after user approval, use the
[Xian Wallet CLI skill](../xian-wallet-cli-skill/SKILL.md).

## Current Wallet Surface

This skill covers two wallet surfaces:

- browser wallet: `xian-wallet-browser`
  - Manifest V3 extension
  - injected `window.xian` provider
  - `@xian-tech/wallet-core` reusable controller and custody logic
- mobile wallet: `xian-wallet-mobile`
  - React Native app
  - mobile-specific controller with storage semantics kept close to
    `wallet-core`

Treat them as sibling products with aligned wallet semantics, not as unrelated
implementations.

Mnemonic accounts share the same indexed derivation with Python's
`Wallet.from_mnemonic(phrase, account_index=n)` and
`HDWallet(phrase).get_wallet(account_index=n)`. Matching phrase and index must
produce the same Xian address across all surfaces; preserve this parity when
changing import or recovery flows. MCP HD-wallet tools accept `account_index`
and default to `0`.

## What They Already Do

Current wallet capabilities include:

- wallet creation and import
- encrypted local seed/private-key storage
- network preset management with active RPC and dashboard URLs
- watched assets with configurable decimals
- direct token sends
- in-wallet DEX swap / trade flows
- advanced contract-call flows
- indexed activity/history reads with local fallback behavior
- MatRiCT private payment profiles and recovery from the committed pool ledger
- lock/unlock flows and encrypted backup export/import
- WalletConnect dapp sessions on mobile

Deeper portfolio analytics can still be product work, but do not describe the
current wallets as lacking activity/history altogether.

## Browser Wallet Model

The browser wallet is provider-first:

- dapps talk to `window.xian`
- the background worker holds custody
- approvals survive MV3 worker suspension
- approval UIs should lead with structured summaries before raw payloads
- the extension includes wallet-owned sends, swaps, watched assets, and review
  activity in addition to dapp-provider requests

Important provider approval kinds:

- `xian_requestAccounts` (connect)
- `xian_switchChain`
- `xian_signMessage`
- `xian_signTransaction`
- `xian_sendTransaction`
- `xian_sendCall`
- `xian_watchAsset`

If you change request semantics, update both the provider handling and the
approval summary/warning logic.

## Mobile Wallet Model

The mobile wallet is app-first:

- direct send flow for token `transfer`
- trade flow for wallet-owned DEX swaps
- advanced transaction screen for generic contract calls
- network status badge that checks current RPC reachability
- explorer links built from the configured dashboard URL
- WalletConnect sessions for dapp-originated requests
- encrypted backup import/export and lock/unlock behavior

If a feature needs arbitrary contract execution, the current product answer is
the advanced transaction flow, not a new one-off screen by default.

## Token Factory And Other Contract Actions

There is no dedicated token-factory UI today.

Use the generic contract-call path instead:

- mobile: Advanced Transaction screen
- browser: provider `xian_sendCall` / wallet approval flow

That is the current place for:

- token factory calls
- governance calls
- admin/operator flows
- any other contract interaction that is not yet a first-class wallet action

Do not pretend the wallet has a dedicated factory workflow if it does not.

## Amounts And Decimals

Current wallet amount behavior:

- direct send flow accepts both `.` and `,` as decimal separators in the UI
- the wallet normalizes `,` to `.`
- keep normalized amount input as text through preview, approval and signing.
  For generic V2 writes use `fixed(text)` from `@xian-tech/client` for a
  decimal and `bigint` for an integer outside the safe JS range. Calling
  `Number(text)` first can erase digits before a wallet displays the request
- watched assets store decimals as display metadata

The current TypeScript SDK defaults to V2. Check the called function's
argument type and the token's settlement precision. In raw generic calls
`"1.25"` is text and `{"__fixed__":"1.25"}` is a decimal.

## Network Settings

Wallets keep:

- active network preset id
- `rpcUrl`
- optional `dashboardUrl`
- optional expected `chainId`

Use:

- RPC for real wallet operations and liveness
- dashboard URL for human explorer links

If a user reports "Node unreachable," validate the RPC endpoint first. A valid
dashboard URL does not make the wallet operational by itself.

## Private XIAN recovery

On an experimental network with the native XIAN pool enabled, confirm the operator’s chain, pool and validating-node profile. Browser and mobile users enter private payments through the native XIAN **Send** and **Receive** screens. Create a fresh one-time invoice, share the complete `.xmi` file directly with the payer and use its full fingerprint for a second-channel check. Keep invoices out of public token transfers.

Manage private XIAN in extension settings or from the mobile home screen. Funding requires separate approval of an exact public allowance and a deposit, each with a successful receipt. A public allowance or revocation can be estimated with the validating node when the user explicitly selects that option. Deposits, payments and withdrawals use local chi budgets. Keep their prepared records on the device until the owner confirms the operation, amount, destination, chain, public fee payer and cap. A withdrawal makes its amount and destination public.

Keep the encrypted private wallet backup, its password and the original network profile. On recovery, scan committed deliveries and spent serials using the selected validator, then check the finalized private balance. Resume an interrupted submission using the saved signed transaction and its receipt hash. Public fee-payer custody is separate.

## When To Add A First-Class Wallet Flow

Add a dedicated wallet screen or action only when at least one of these is
true:

- the flow is common enough that generic contract-call UX is no longer good
  enough
- the flow needs special validation or summaries to avoid user mistakes
- the flow depends on wallet-managed secrets or recovery state

Otherwise prefer:

- advanced transaction flow
- provider request approvals
- watched-asset metadata updates

## Implementation Guidance

- keep browser and mobile backup/snapshot semantics aligned
- keep network preset semantics aligned
- prefer adding reusable logic in `wallet-core` or a wallet controller layer
  before duplicating UI-specific logic
- when changing approval semantics, review the structured approval copy and
  warnings, not just the request transport
- when changing privacy flows, review snapshot export/import and stale-history
  checks at the same time

## Validation

Use the repo-native checks for the affected wallet:

```bash
# If wallet work depends on sibling xian-js changes
cd ../xian-js
npm install
npm run build

# Browser wallet
cd ../xian-wallet-browser
npm install
npm run validate

# Browser extension smoke / visual checks when UI behavior changes
npx playwright install chromium
npm run test:browser --workspace xian-wallet-extension
npm run test:visual --workspace xian-wallet-extension

# Mobile wallet
cd ../xian-wallet-mobile
npm install
npm run typecheck
npm run test
```

Both wallet repos currently use npm with committed `package-lock.json` files.
Do not switch them to another JS package manager as part of wallet work unless
that migration is an explicit task.
