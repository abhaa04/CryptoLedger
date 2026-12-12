# CryptoLedger — Product Requirements Document

**Version:** 1.0 | **Status:** Ready for implementation
**Target effort:** 16–25 hours over 4–5 days | **Software budget:** ₹0

## 1. Product overview
CryptoLedger is a local, educational cryptocurrency and digital transaction simulator. It demonstrates blockchain integrity, Proof of Work, digital signatures, monetary issuance, transaction fees and tokenomics analytics. Users create wallets, mine CLX coins, submit signed transfers, inspect blocks and analyse network activity. CLX has no monetary value. This is a single-user, single-node prototype, not a decentralized or production payment network.

## 2. Goals and scope
- Implement a blockchain from scratch using Python and standard cryptographic libraries.
- Support wallet creation, signed transfers, mining, balance validation and persistence.
- Provide a polished Streamlit interface and reproducible financial experiments.
- Reject invalid transactions, replay attempts, overspending and invalid chains.
- Deliver a documented, tested repository that runs locally without paid services or API keys.

**Out of scope:** React, FastAPI, SQL databases, real-money trading, external blockchain integration, smart contracts, P2P networking, authentication, cloud deployment, portfolio optimization, ML fraud detection and live market data.

## 3. Technology and repository
Python 3.11+, Streamlit, cryptography (Ed25519), pandas, Plotly, pytest; standard library hashlib, json, pathlib, datetime, decimal, secrets and time. No external services. Pin tested dependency versions in requirements.txt. Support Windows PowerShell and ordinary local execution.

```text
CryptoLedger/
  app.py
  core/
    __init__.py
    block.py
    blockchain.py
    wallet.py
    transaction.py
    tokenomics.py
  utils/
    __init__.py
    storage.py
    analytics.py
  data/
    .gitkeep
  tests/
    test_blockchain.py
    test_transactions.py
    test_tokenomics.py
    test_storage.py
  docs/
    experiments.md
  README.md
  requirements.txt
  .gitignore
  PRD.md
```

## 4. Monetary and protocol rules
| Parameter | Requirement |
|---|---|
| Currency | CryptoLedger Coin (CLX) |
| Precision | 8 decimal places; 1 CLX = 100,000,000 integer base units |
| Genesis supply | Zero |
| Maximum issuance cap | 21,000,000 CLX |
| Initial reward | 50 CLX |
| Reward halving | Every 100 mined blocks; height 1–100 receives 50 CLX, 101–200 receives 25 CLX |
| Reward formula | min(remaining cap, initial_reward_units // 2**((height-1)//100)) for height >= 1 |
| Fee | 0.1% of transfer amount, rounded up to nearest base unit |
| Difficulty | Fixed 3 leading hexadecimal zeroes for the main ledger |
| Hash | SHA-256 over deterministic UTF-8 JSON |
| Signature | Ed25519 |
| Chain ID | cryptoledger-local-v1 |

The halving schedule implies a lifetime issuance of at most 10,000 CLX (slightly less due to integer rounding), so the 21 million cap is a safety ceiling, not a reachable supply target. Display the effective projected supply separately. Fees redistribute existing coins; they never increase supply. No floating-point arithmetic in ledger amounts. Parse user input as Decimal, reject nonfinite values and precision beyond 8 decimals.

## 5. Data model and invariants
### Block
Fields: index (int), timestamp (UTC ISO 8601 string), previous_hash (64-character hex), transactions (ordered list), nonce (nonnegative int), difficulty (int), hash (64-character hex). Hash all fields except hash using json.dumps(sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False). Genesis is deterministic: index 0, timestamp 1970-01-01T00:00:00Z, previous_hash 64 zeros, empty transactions, nonce 0, difficulty 0. Genesis is exempt from mining; compare it to the exact expected genesis.

### Transfer
Fields: type='transfer', chain_id, sender, recipient, amount_units, fee_units, nonce, public_key (hex), signature (hex), tx_id. Sign canonical JSON of type, chain_id, sender, recipient, amount_units, fee_units, nonce and public_key. tx_id is SHA-256 of the canonical signed transaction including signature but excluding tx_id. Require sender address = SHA-256 of raw public key bytes; verify signature and recompute tx_id. Addresses are 64 lowercase hex characters. Require positive integer amount, exact fee, different sender and recipient, correct chain ID and next sequential sender nonce starting at 0. Reject duplicate IDs. Do not accept arbitrary extra fields or boolean values as integers.

### Coinbase
Fields: type='coinbase', recipient, height, amount_units, tx_id. tx_id hashes all fields except tx_id. Exactly one coinbase per mined block, placed last. Amount equals scheduled issuance plus fees of that block. No signature required. Coinbase cannot enter the pending pool. Process transfers before coinbase so same-block rewards cannot be spent. Genesis has no coinbase.

### Wallet
Fields: label, address, public_key, private_key (local demo storage only). Use Ed25519PrivateKey.generate(); serialize raw keys using cryptography. Never implement cryptographic primitives manually. Derive balances and confirmed nonces by replaying the validated chain; never trust cached balances.

### State
Persist schema_version, chain_id, blocks and pending transactions in data/blockchain.json. Store demo keys separately in data/wallets.local.json. All data files containing keys or runtime state are gitignored. Local wallet keys are unencrypted demo keys: show an explicit warning; never use real wallet keys or funds.

## 6. Functional requirements
| ID | Priority | Requirement and acceptance criteria |
|---|---|---|
| FR-01 | P0 | Initialize deterministic genesis on first launch; repeated launches load existing state without duplicating genesis. |
| FR-02 | P0 | Create named wallets; generate unique key pairs and addresses; persist locally; display confirmed and available balances without displaying private keys. |
| FR-03 | P0 | Submit transfer using a locally owned sender and valid recipient address; calculate fee, show total debit, sign and add to pending pool only after validation. |
| FR-04 | P0 | Reject malformed, zero/negative, excessive-precision, self-transfer, invalid-signature, wrong-chain, duplicate, wrong-nonce and insufficient-funds transactions. Failed operations must not mutate state. |
| FR-05 | P0 | Reserve pending outgoing amounts plus fees; validate sequential pending nonces; do not spend unconfirmed incoming funds. |
| FR-06 | P0 | Mine a block to a selected local wallet; include pending transfers and coinbase; search nonce until hash meets difficulty; validate candidate before commit; clear included pending entries only on success. Allow empty blocks to earn rewards. |
| FR-07 | P0 | Validate full chain: genesis, indices, hash links, recomputed hashes, difficulty, Proof of Work, transaction IDs, signatures, nonces, balances, coinbase and supply cap. Return useful error reasons. |
| FR-08 | P0 | Persist state after wallet creation, transfer submission and mining. Use temporary files and atomic replacement. Validate loaded state and pending pool; report corruption and block writes rather than silently reset. |
| FR-09 | P0 | Dashboard shows circulating supply, blocks mined excluding genesis, wallet count, confirmed transfers, pending transfers and chain validity. |
| FR-10 | P0 | Explorer lists blocks newest first; show index, time, hash, previous hash, nonce, difficulty, transfers and coinbase details. Search by block index or transaction ID. |
| FR-11 | P1 | Tokenomics chart compares cumulative issuance under fixed and halving rewards; calculate effective supply, reward schedule and next reward. Apply cap and integer rounding. |
| FR-12 | P1 | Transaction analytics: confirmed transfer volume, mean transfer size, total fees, wallet balances and transfers per block. Exclude coinbase from transfer metrics. |
| FR-13 | P1 | Mining benchmark: run independent synthetic block trials at difficulty 1–4, at least 5 trials per level, record attempts and elapsed time, compare mean attempts with 16**difficulty. Never alter the real ledger. |
| FR-14 | P1 | Demo reset with explicit confirmation; reset local ledger and wallets only. |

P0 = mandatory MVP; P1 = implement if time permits. Do not sacrifice validation or tests for optional features.

## 7. User interface
Use Streamlit sidebar navigation with five pages. Consistent spacing, readable metrics, restrained colours, clear empty states and error/success feedback. No custom frontend framework.

| Page | Components |
|---|---|
| Dashboard | KPI cards, integrity status, supply growth, balance distribution, optional tokenomics and benchmark panels |
| Wallets | Create wallet form, wallet list, copyable public addresses, confirmed/available balance |
| Transfer | Sender selector, recipient address or local wallet selector, amount input as text, fee and total preview, submit button, pending list |
| Mining | Miner selector, current reward, difficulty, pending count, mine button, resulting hash, attempts and elapsed time |
| Explorer | Block/transaction search, expandable block records, transaction table, validate chain action |

Use Streamlit forms and session state to avoid repeating mutations on reruns. Reload persisted state as needed. The prototype supports one local process and one active user; concurrent writes are unsupported. Do not expose it publicly.

## 8. Core implementation contracts
- `Block.calculate_hash() -> str`; `Block.mine(difficulty) -> mining statistics`.
- `Wallet.generate(label) -> Wallet`; `Wallet.sign(payload) -> signature`.
- `Transaction.create_signed(...) -> Transaction`; `Transaction.verify() -> bool`.
- `Blockchain.get_balance(address) -> int`; `get_available_balance(address) -> int`; `get_next_nonce(address) -> int`.
- `Blockchain.add_transaction(tx)` validates before mutation; `mine_pending(miner_address)` builds and validates a candidate before committing; `validate_chain()` returns validity and reason.
- `tokenomics.block_reward(height, issued_units) -> int`; `calculate_fee(amount_units) -> int`; `project_supply(...)`.
- `storage.load_state()` and `save_state()` handle schema and atomic persistence.
- Keep business logic independent of Streamlit. Use dataclasses or simple typed classes; avoid unnecessary abstraction. Core methods should be testable without launching UI.

## 9. End-to-end acceptance scenario
1. Create Alice and Bob wallets; both balances are zero.
2. Mine block 1 to Alice: Alice = 50 CLX.
3. Alice submits 10 CLX to Bob: fee = 0.01 CLX; Alice confirmed = 50, available = 39.99; Bob confirmed = 0.
4. Mine block 2 to Bob: Alice = 39.99, Bob = 60.01; total issued = 100 CLX, confirmed transfer volume = 10 CLX, fees = 0.01 CLX.
5. Attempt overspending and replay of the confirmed transfer; both rejected.
6. Modify the transfer amount in a copy of the ledger; validation fails.
7. Restart application; valid balances, blocks and wallet keys persist.

## 10. Testing requirements
Use pytest and temporary directories; no network calls. Use reduced difficulty in isolated test chains with explicit configuration, never accept altered difficulty in production ledger validation.
- Deterministic hash and genesis; mining meets target; tampered hash/link/transaction fails validation.
- Valid signature passes; changed amount/recipient/nonce/signature fails; sender-public-key mismatch fails.
- Reject invalid amounts, wrong fees, replay, pending double spend, invalid nonce and unconfirmed spending.
- Reject unauthorized coinbase, excess reward, duplicate coinbase, invalid block difficulty and supply cap violations.
- Verify reward boundary heights 100/101 and 200/201, fee rounding and conservation of supply.
- Verify save/load round trip, corrupt file handling and no mutation on validation failure.
- Verify the end-to-end scenario above; manually smoke-test all five UI pages.

## 11. Implementation schedule
| Day | Hours | Deliverable |
|---|---:|---|
| 1 | 4.5 | Environment, canonical serialization, Block, genesis, mining and structural validation |
| 2 | 4.5 | Wallets, signatures, transfers, pending pool, monetary rules and full validation |
| 3 | 4.5 | Persistence, five Streamlit pages and integration tests |
| 4 | 4.5 | Analytics, tokenomics, benchmark, end-to-end tests and documentation |
| 5 | 4 | Buffer, UI refinement, bug fixes, final experiment results and demo recording |

For a four-day schedule, omit the benchmark and advanced analytics first; retain the reward schedule, basic supply chart and all P0 requirements. Total planned effort: 22 hours. Timing is an estimate, not a guarantee.

## 12. Documentation and definition of done
README must include overview, architecture, setup, usage, screenshots (only if actually captured), monetary rules, demo scenario, test commands, research findings and limitations. Document measured benchmark results only after running experiments; do not fabricate data. Explain single-node trust assumptions, lack of decentralization, local plaintext demo keys, fixed difficulty, lack of real value and inability to prevent an attacker with full local write access from rewriting the entire ledger.

Run locally:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py
```

Done when all P0 acceptance criteria pass, automated tests pass, the end-to-end scenario works, the application restarts successfully, and documentation accurately reflects implemented features. Report unfinished P1 items explicitly.

## 13. Instructions for Codex
1. Inspect the existing repository before modifying files; preserve useful work and user changes. Treat this PRD as the source of truth.
2. Implement in day/milestone order. Start with Day 1 only unless explicitly asked to continue. Provide a short implementation plan, then write actual code and tests.
3. Run relevant tests after each milestone. Fix failures before progressing. Do not claim tests passed unless actually executed.
4. Do not introduce paid APIs, cloud dependencies, additional frameworks or unrelated features. Do not commit secrets or runtime data. Do not push or deploy without user authorization.
5. At the end of each milestone report files changed, commands run, test results, remaining work, limitations and any deviations from this PRD. Ask before making material scope changes.
