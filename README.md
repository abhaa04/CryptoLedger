# CryptoLedger

CryptoLedger is a single-node Python simulator for learning how signatures, Proof of Work and account balances interact. CLX has no real value.

**Day 2 warning** - Demo private keys are unencrypted in memory. Never use real keys or funds. Wallets, blocks and pending transfers disappear when Python exits. There is no persistence or Streamlit interface yet.

## Setup and tests

Run from the project directory in PowerShell with Python 3.11 or newer. These commands use Python 3.12. Skip environment creation if already set up.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

## Mine and transfer CLX

```powershell
@"
from decimal import Decimal
from core.blockchain import Blockchain
from core.wallet import Wallet
from core.transaction import Transaction
from core.tokenomics import UNIT, parse_amount

chain = Blockchain()
alice, bob = Wallet.generate('Alice'), Wallet.generate('Bob')
chain.mine_pending(alice.address)
tx = Transaction.create_signed(alice, bob.address, parse_amount('10'),
                               chain.get_next_nonce(alice.address))
chain.add_transaction(tx)
print('Fee', Decimal(tx.fee_units) / UNIT)
print('Alice available', Decimal(chain.get_available_balance(alice.address)) / UNIT)
chain.mine_pending(bob.address)
for wallet in (alice, bob):
    print(wallet.label, Decimal(chain.get_balance(wallet.address)) / UNIT)
print(chain.validate_chain())
"@ | .\.venv\Scripts\python.exe -
```

Alice earns 50 CLX and sends 10 CLX plus a 0.01 CLX fee. Her available balance drops to 39.99 immediately. Bob receives 10 CLX on confirmation plus 50 CLX issuance and the fee for mining. The final 39.99 and 60.01 CLX balances sum to 100 CLX. Fees redistribute existing coins.

## How the ledger works

- **Wallets** in `core/wallet.py` use Ed25519 keys. SHA-256 of the raw public key identifies the account. The private key signs locally and never enters a transaction.
- **Transfers** in `core/transaction.py` sign the chain ID, transfer type, parties, amount, fee, public key and sequential sender nonce. The transaction ID also commits to the signature. The nonce starts at zero and prevents replay.
- **Money** in `core/tokenomics.py` uses 100,000,000 integer units per CLX. Decimal input permits eight places. The 0.1% fee rounds up to a whole unit. Starting at 50 CLX, issuance halves every 100 blocks with integer truncation. The schedule yields slightly under 10,000 CLX over its lifetime, well below the 21 million CLX ceiling.
- **Blocks** in `core/block.py` hash ordered transactions and block metadata using canonical JSON and SHA-256. Mining searches nonces from zero for three leading hexadecimal zeroes. Genesis is fixed at the Unix epoch with zero supply and no mining.
- **Validation** in `core/blockchain.py` checks links and proof, then replays signed payments in order. Each mined block ends with exactly one coinbase paying issuance plus fees. Pending payments reserve debits without crediting incoming funds. Use `mine_pending` in place of Day 1's synthetic `mine_block`.

## Limitations

This educational ledger replays history for each query, which favors clarity over speed. Mining accepts a valid address supplied by the caller. Local wallet selection belongs to the future UI. No peers or external checkpoint protect against someone rewriting and re-mining the entire local ledger. Analytics and benchmarks are pending.

See [project requirements](CryptoLedger_PRD.md).
