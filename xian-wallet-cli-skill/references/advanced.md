# Advanced wallet workflows

## DEX and NFT

- Quote with `dex quote TOKEN_IN TOKEN_OUT AMOUNT --from SENDER`.
  When an allowance is needed, request a separate `dex allowance` proposal
  for the exact amount and specified router. Wait for its finalized receipt
  before `dex prepare`. Review the input token, minimum received, recipient,
  route, and deadline. Use a zero allowance if the owner asks to revoke it.
  Swaps use up to three pools. `path` has their numbers and `route` the tokens.
  `fee_tokens` take a fee of their own. While `includes_token_fees` is `false`,
  less arrives than quoted. It becomes `true` once the allowance is there.
- Use `nft inspect COLLECTION TOKEN_ID` to verify ownership and metadata.
  Use `nft transfer COLLECTION TOKEN_ID --from SENDER --to RECIPIENT
  --out proposal.json` through the regular approval pipeline.

## x402

- `x402 quote URL --from SENDER --to PAYEE --asset currency --max-amount AMOUNT
  --settlement CONTRACT --out offer.json` pins the chain, resource, payee,
  settlement contract and payment ceiling. For another XSC-002 token, use
  its exact contract name as `--asset` and quote the maximum in that token.
  Confirm the buyer has approved that asset before signing.
- Ask the owner or trusted signer to review and approve the exact offer with
  `x402 approve offer.json --account NAME --out payment.json`. A new account needs one
  earlier transaction for this. The agent can relay it with
  `x402 submit offer.json payment.json --out response.data`.
  Recover from an uncertain HTTP response using the same signed payment ID.
  Approval grants for token transfers do not cover x402 permits.

## Dapps

- The owner pairs with `walletconnect pair --account ACCOUNT --network PROFILE`
  and reviews each write request in the terminal. The service requires the
  optional installed transport and the owner's configured Reown project ID.

## Private XIAN

Check the selected validating node’s current per-transaction limit before
preparing and again before signing. If the cap is lower, have the owner review
a revised budget. Half of unused chi is charged on paid transactions, rounded
down. Expiry of the outer approval cannot revoke a copied native record.

- For private XIAN, use the owner's pinned local engine and trusted validating node.
  The owner sets `XIAN_MATRICT_ENGINE` to the absolute bundle path and
  `XIAN_MATRICT_ENGINE_SHA256` to its separately approved installation digest.
  Never derive these values from a payment, accept remote code or request a password.
  The owner can open `ui` → **Private XIAN**, or run `private create --out WALLET`.
  Preserve the encrypted wallet with `account backup --private-wallet WALLET
  --out COPY`. Ask the owner to keep custody files and passwords local.
- `receive --private-wallet WALLET --out INVOICE` creates a one-time invoice.
  Share it with the intended payer over their authorized channel. Authenticate
  the full invoice fingerprint separately when needed. The payer prepares with
  `send --private-wallet WALLET --from PUBLIC_FEE_PAYER --to INVOICE
  --amount XIAN --review-only`. This creates no record. These commands accept
  decimal XIAN with up to eight decimal places. With `--invoice-fingerprint HEX` the local wallet
  checks the exact file against the supplied SHA-256 digest.
- `private deposit WALLET --from PAYER --amount XIAN --out PLAN` prepares
  either an exact public allowance or the deposit. Read the operation, obtain
  approval and confirm its committed receipt. If it was the allowance,
  repeat with a fresh output file for the deposit. A withdrawal uses
  `private withdraw WALLET --from PAYER --amount XIAN --out PLAN`, and goes to
  the payer's account unless `--to PUBLIC_ADDRESS` names another. The amount at either boundary and the withdrawal address are
  public. A public fee payer or sponsor is visible. With private fees the amount of the fee is visible and the public payer address is absent.
- On an opted-in experimental network, the owner can preview an account-free
  fee with `private spend WALLET --invoice INVOICE --amount XIAN --review-only`.
  For a public withdrawal replace the invoice with `--withdraw-to ADDRESS`.
  The owner reviews the network, pool, mode, recipient, amount, fee and total locally.
  Owner-controlled automation must supply that preview’s `--review-id` with
  `--authorize-and-submit`, the exact `--fee` and a new `--receipt` path.
  Keep the ID local. A changed wallet or payment requires new owner review.
  Never feed a newly computed ID directly into a submission. An XPF1 payment needs
  four notes and two disjoint rings. On a separately enabled test pool, add
  `--single-proof` to the invoice preview for XPF2. Two notes must cover
  the payment and fee. Never switch modes automatically. A withdrawal
  needs two notes and already uses one proof. Keep the
  hash for recovery and verify finality before retrying. Never silently switch
  to a public payer or forward a bearer frame to an agent.
- A public-fee payment spends two private pieces. When `private status` reports a single
  piece, run `private prepare-spending WALLET --from PAYER --out PLAN` first.
- Native deposits, payments and withdrawals use local numeric fee ceilings:
  5,600 chi for a deposit and 43,800 for the others unless `--chi-limit` sets one.
  Public `currency.approve` can be simulated. To cancel an outstanding
  allowance, prepare `private revoke --from PAYER --out PLAN`, authorize the
  public proposal and confirm its receipt.
- Creating the native record authorizes the movement independently of the
  outer fee payer. The human must consent, or their trusted local process must
  explicitly pass `--authorize-record`. Keep the resulting 0600 proposal on
  the owner's device for local approval/submission. No agent, remote signer or
  RPC simulator should receive the raw draft. Anyone with it can relay a
  payment/withdrawal or enroll the same deposit outputs first.
- Keep the intended private amount and invoice in the local owner review.
  The detached public pay proposal conceals both. Authenticate the proposal
  ID from trusted local preparation and pass it to the signer using
  `approve --expected-proposal-id ID`. Track the signed transaction by hash
  with `receipt` or `activity --private --refresh`. Resume an uncertain
  submission using its existing signed bytes.
- Restore with `account restore-backup COPY --private-out WALLET` and use
  `private status WALLET` to scan committed notes and reconcile local receipts.
  On a `pending_checkpoint` error, retry sync after the next block commits.
  The sampled state can require its successor header. A first-block pin
  identifies the network but cannot authenticate arbitrary RPC responses.
  Existing `shielded` scripting commands retain integer atomic amounts. One
  XIAN equals 100,000,000 atoms.
- For optional encrypted exchange the owner creates a fresh local key with
  `private exchange-key --out KEY` for each counterparty. Use
  `private receive WALLET --invoice-key-file INVOICE_KEY --out INVOICE`
  and `private send WALLET --invoice-key-file INVOICE_KEY` with the usual
  payer, invoice, amount and output options. Confirm the decrypted invoice
  fingerprint independently. Keep keys, passwords and records out of chat.
- Only a human-approved private payment can be handed to a willing sponsor.
  The owner runs `private request-sponsor WALLET --sponsor ADDRESS --to INVOICE
  --amount XIAN --invoice-key-file INVOICE_KEY --invoice-fingerprint HEX
  --key-file SPONSOR_KEY --out REQUEST`. Use a separate authenticated private
  channel for each fresh key. The sponsor checks the independently agreed ID
  with `private sponsor REQUEST --from ACCOUNT --key-file SPONSOR_KEY
  --request-id HEX --max-chi 43800 --out PLAN`, then reviews and separately
  approves the exact proposal. The public fee payer and time remain visible.
  The local delay and expiry cannot revoke the inner payment. Check committed
  results before retrying. Never automate either party's authorization.
