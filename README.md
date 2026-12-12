# CryptoLedger

CryptoLedger is a local Python simulator for learning how a blockchain records ordered data. CLX has no real value. Day 1 covers only in-memory block structure, mining and tamper detection. See [the project requirements](CryptoLedger_PRD.md).

## Run locally in PowerShell

Use Python 3.11 or newer. The commands below use the tested Python 3.12 launcher and work without activating the environment. Run them from the project directory.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

The runtime uses only the standard library. pytest is the only direct test dependency. Tests run offline.

## Mine a block and see tamper detection

```powershell
@"
from core.blockchain import Blockchain

chain = Blockchain()
print(chain.mine_block([{"amount_units": 10}]))
print(chain.blocks[-1])
print(chain.validate_chain())

chain.blocks[1].transactions[0]["amount_units"] = 11
print(chain.validate_chain())
"@ | .\.venv\Scripts\python.exe -
```

The first check should return True. Changing the sample amount leaves the original digest in place, so the second check should report a hash mismatch at block 1. Every run starts fresh. The example data moves no funds.

## How it works

- **Encoding and hashing** in `core/block.py` use compact, sorted JSON with ASCII escapes and UTF-8 encoding. Object key order has no effect. Transaction order matters. SHA-256 covers every block field except the stored hash, which would otherwise depend on itself.
- **Genesis** in `core/blockchain.py` starts at index zero with the Unix epoch in UTC, 64 zero characters for its previous hash, an empty transaction list, zero nonce and zero difficulty. It issues zero CLX and requires no mining.
- **Proof of Work** tries consecutive nonces starting at zero until the digest starts with three hexadecimal zeroes. Each digit represents four bits, so a uniformly distributed digest has a 1 in 4,096 chance of qualifying. Actual attempts vary. Mining reports attempts including the successful one and elapsed seconds.
- **Validation** checks the existing chain and the candidate before appending. It checks exact genesis, positions, UTC timestamps, nonce and payload structure, hash links, recomputed digests, configured difficulty and proof. Re-mining an edited block changes the digest referenced by its successor. The first failure includes a reason.
- **Tests** in `tests/test_blockchain.py` exercise the default target and explicitly isolated chains with reduced difficulty. The validator never takes its expected difficulty from a block.

## Scope and trust

This single-node exercise has no independent peers or trusted external checkpoint. A writer with full local access can replace a suffix and redo its work, or rewrite the entire history after genesis. Structural validity alone cannot establish ownership or authorize payments.

The planned currency uses 100,000,000 integer units per CLX. Rewards, fees, supply rules, signatures, wallets and balance checks are outside Day 1. There is no persistence, interface or benchmark yet. Use synthetic data only. Never enter real keys or funds.
