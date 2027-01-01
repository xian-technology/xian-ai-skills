---
name: xian-wallet
description: Implement or debug the Xian browser extension and the shared React Native wallet app for mobile and Tauri desktops, including window.xian, WalletConnect, approvals, hybrid account recovery, private payments and transaction review.
---

# Xian browser, mobile and desktop wallets

For a terminal transfer or an agent grant, use `xian-wallet` and its
[operator guide](https://github.com/xian-technology/xian-wallet-cli/blob/main/docs/WALLET.md).

## Locate the change

- `xian-wallet-browser` uses a Manifest V3 extension. Put custody, durable
  requests and permission policy in `packages/wallet-core`. Keep the bridge,
  background worker and review pages in `apps/wallet-extension`.
- `xian-wallet-app` shares React Native screens and the wallet controller
  across mobile and desktop. Check `src/desktop` and `src-tauri` for the
  Tauri 2 integration. Keep platform-specific changes separate from shared
  screens and compare recovery behavior on both platforms.
- Both consume `@xian-tech/client` from `xian-js` for signing and RPC.
  Keep amounts, chain identity and signed bytes consistent across clients.

## Accounts and recovery

Check the selected chain’s account policy before choosing a signing path.
An account of a phrase has two addresses: one for strict networks and one for
all others. Show only the one that works on the selected network. A new account
is ready at once. Nobody registers or pays anything, and its first transaction
carries the public keys. Once a chain ID is known as strict, keep that, whatever a
node says later: money sent to the other address there could be lost.

An old address that a strict network lists can move to new keys once. A rotation
replaces the keys of an account, and the phrase alone no longer opens it. Have the
owner save and reopen the encrypted master before submission, then verify the
committed account. Keep the master offline. An active credential can spend.
Rotation and recovery require the current recovery credential. Keep these
controls inside trusted wallet UI.

The same phrase and index must give the same address on every surface. Preserve
this parity when changing import or recovery flows. The address for strict networks
is that of `XianAccount.fromPhrase(phrase, n)` in `@xian-tech/client` and
`AccountWallet.from_mnemonic(phrase, account_index=n)` in Python. The one for all
others is that of `Wallet.from_mnemonic(phrase, account_index=n)`. The MCP server
asks the node and returns the right one.

## Review and finality

Bind a review to the origin or session, account, network and exact payload.
Show recipient, contract, function, arguments, fee cap and any separate
allowance. Invalidate stale reviews on account or network changes. Test
cancellation, a switch while waiting and duplicate submissions. Distinguish
signing from broadcasting. On a lost response keep the hash, reconcile the
original receipt and respect SDK nonce quarantine. Only a successful receipt
confirms execution. Treat the native response `tx already exists in mempool`
as pending. Follow the original hash through finalization and test receipt
recovery after a disconnect. Label local activity separately from indexed history.

For public calls use `feePolicyFromSimulation(simulation)` from
`@xian-tech/client`. Before simulation or when it returns `null`, read
`client.getFeePolicy()`. Show `executionFee(used, policy)` for the estimate
and use `feeReservation(budget, policy)` for Max. Keep the margin within
`policy.maxTxChi` even on a free network. A zero estimate or missing rate
cannot establish free mode.

## Browser Wallet Model

The worker uses the browser-supplied frame origin. Reject opaque origins.
Content scripts carry provider requests and status polling. Only packaged
popup and approval pages can issue management or approval commands. Test
worker suspension between request and decision, including origin binding.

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

## Mobile and Desktop Wallet Model

Grant only required Xian methods and events on the active chain. Check the
live WalletConnect session, method, chain and account on every request.
Test revoked sessions and optional scopes. Keep external message signatures
bound to the chain and account. Share the SDK nonce owner across screens and
WalletConnect for the same network configuration.

- direct send flow for token `transfer`
- trade flow for wallet-owned DEX swaps
- advanced transaction screen for generic contract calls
- network status badge that checks current RPC reachability
- explorer links built from the configured dashboard URL
- WalletConnect sessions for dapp-originated requests
- encrypted backup import/export and lock/unlock behavior

For generic token factory, governance or admin calls, use Advanced Transaction
in the app or `xian_sendCall` through the browser approval flow. Give a flow
its own screen when it requires specialized validation, recovery or custody.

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

For a CLI Malachite localnet, take `nodes[].rpc_url` and `chain_id` from
`xian network localnet status --home "$HOME_DIR"`. Its first RPC normally
uses port 37000. The browser wallet's loopback default uses port 26657.
A phone's loopback reaches the phone itself. Use an approved connection
to the development host and check the selected chain before enabling writes.

If a user reports "Node unreachable," validate the RPC endpoint first. A valid
dashboard URL does not make the wallet operational by itself.

## Private XIAN recovery

Keep private payments on a verified paid policy. For a confirmed refusal,
use the SDK's `PrivatePaymentRefused` message. For `PrivatePaymentUnknown`,
check the original transaction status before trying again. Never include raw
node replies or signed transaction bytes in activity or error messages.

On an experimental network with the native XIAN pool enabled, confirm the operator’s chain, pool and validating-node profile. Browser and mobile users enter private payments through the native XIAN **Send** and **Receive** screens. Create a fresh one-time invoice, share the complete `.xmi` file directly with the payer and use its full fingerprint for a second-channel check. Keep invoices out of public token transfers.

Manage private XIAN in extension settings or from the mobile home screen. Funding requires separate approval of an exact public allowance and a deposit, each with a successful receipt. A public allowance or revocation can be estimated with the validating node when the user explicitly selects that option. Deposits, payments and withdrawals use local chi budgets. Keep their prepared records on the device until the owner confirms the operation, amount, destination, chain, public fee payer and cap. A withdrawal makes its amount and destination public.

Keep the encrypted private wallet backup, its password and the original network profile. On recovery, scan committed deliveries and spent serials using the selected validator, then check the finalized private balance. Resume an interrupted submission using the saved signed transaction and its receipt hash. Public fee-payer custody is separate.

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

# Mobile and desktop wallet
cd ../xian-wallet-app
npm install
npm run typecheck
npm run test

# Desktop UI checks with Playwright browsers installed
npm run desktop:export
npm run desktop:test
```

Both wallet repos currently use npm with committed `package-lock.json` files.
Do not switch them to another JS package manager as part of wallet work unless
that migration is an explicit task.
