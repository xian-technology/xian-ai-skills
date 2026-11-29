# Advanced wallet workflows

## DEX and NFT

- Quote with `dex quote TOKEN_IN TOKEN_OUT AMOUNT --from SENDER`.
  When an allowance is needed, request a separate `dex allowance` proposal
  for the exact amount and specified router. Wait for its finalized receipt
  before `dex prepare`. Review the input token, minimum received, recipient,
  pair, and deadline. Use a zero allowance if the owner asks to revoke it.
- Use `nft inspect COLLECTION TOKEN_ID` to verify ownership and metadata.
  Use `nft transfer COLLECTION TOKEN_ID --from SENDER --to RECIPIENT
  --out proposal.json` through the regular approval pipeline.

## x402

- `x402 quote URL --from SENDER --to PAYEE --asset TOKEN --max-amount AMOUNT
  --settlement CONTRACT --out offer.json` pins the chain, resource, payee,
  settlement contract and payment ceiling.
- Ask the owner or trusted signer to review and approve the exact offer with
  `x402 approve`. The agent can relay it with
  `x402 submit offer.json payment.json --out response.data`.
  Recover from an uncertain HTTP response using the same signed payment ID.
  Approval grants for token transfers do not cover x402 permits.

## Dapps and private XIAN

- The owner pairs with `walletconnect pair --account ACCOUNT --network PROFILE`
  and reviews each write request in the terminal. The service requires the
  optional installed transport and the owner's configured Reown project ID.
- A native private wallet uses `shielded create --out BACKUP` and
  `shielded invoice BACKUP --out INVOICE` on an enabled network. Keep the
  password and encrypted backup on the owner's machine with the local
  `xian-matrict-wallet` engine. Fetch the complete pool history from the
  owner's validating node. A receiving invoice is public and single-use.
- `shielded allowance --from SPONSOR --amount ATOMS --out ALLOWANCE` prepares
  the exact public deposit allowance. Submit it and confirm success first.
  One XIAN equals 100,000,000 atoms. For `shielded prepare ACTION BACKUP
  --from SPONSOR --amount ATOMS --out PLAN`, the actions are `deposit`,
  `transfer --to INVOICE_FILE` and `withdraw --to PUBLIC_ACCOUNT`.
  The owner reviews the private amount and destination during local
  preparation. Relay only the public proposal and the corresponding approval.
  Track the receipt by hash. Ordinary transfer grants cover their explicit
  scope. The public fee payer and network connection remain observable.
- The owner can restore an encrypted backup with `shielded restore BACKUP
  --out RESTORED`, then `shielded sync RESTORED` to discover current notes.
  For historical note files use the optional legacy-archive extra and
  `shielded archive import-seed`, `sync` or `export-recovery` on the original
  chain and contract.
