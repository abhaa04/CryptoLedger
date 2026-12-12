from copy import deepcopy
from dataclasses import asdict, replace

import pytest

from core.blockchain import Blockchain
from core.tokenomics import UNIT, parse_amount
from core.transaction import Transaction, coinbase, digest
from core.wallet import Wallet


@pytest.fixture
def funded():
    chain = Blockchain(test_difficulty=1)
    alice, bob = Wallet.generate("Alice"), Wallet.generate("Bob")
    assert alice.address != bob.address and alice.private_key not in repr(alice)
    assert chain.get_balance(alice.address) == chain.get_balance(bob.address) == 0
    chain.mine_pending(alice.address)
    return chain, alice, bob


def test_acceptance(funded):
    chain, a, b = funded
    tx = Transaction.create_signed(a, b.address, 10 * UNIT, 0)
    assert tx.verify() and tx.fee_units == parse_amount("0.01")
    chain.add_transaction(tx)
    assert chain.get_balance(a.address) == 50 * UNIT
    assert chain.get_available_balance(a.address) == parse_amount("39.99")
    assert chain.get_available_balance(b.address) == 0
    chain.mine_pending(b.address)
    assert not chain.pending and chain.validate_chain()[0]
    assert chain.get_balance(a.address) == parse_amount("39.99")
    assert chain.get_balance(b.address) == parse_amount("60.01")
    assert chain.get_balance(a.address) + chain.get_balance(b.address) == 100 * UNIT
    with pytest.raises(ValueError, match="Duplicate"):
        chain.add_transaction(tx)
    assert not chain.pending


def test_reservations(funded):
    chain, a, b = funded
    first = Transaction.create_signed(a, b.address, 30 * UNIT, 0)
    chain.add_transaction(first)
    before = deepcopy(chain.pending)
    for tx in (first, Transaction.create_signed(a, b.address, 20 * UNIT, 1),
               Transaction.create_signed(a, b.address, 1, 2),
               Transaction.create_signed(b, a.address, 1, 0),
               coinbase(b.address, 2, 1)):
        with pytest.raises(ValueError):
            chain.add_transaction(tx)
        assert chain.pending == before
    assert chain.get_next_nonce(a.address) == 1
    chain.add_transaction(Transaction.create_signed(a, b.address, 1, 1))
    chain.mine_pending(a.address)
    assert chain.get_next_nonce(a.address) == 2


@pytest.mark.parametrize("change", [
    {"sender": "a" * 64}, {"recipient": "b" * 64}, {"nonce": 1},
    {"amount_units": 2}, {"signature": "0" * 128}, {"chain_id": "other"},
    {"fee_units": 2}, {"nonce": False}, {"amount_units": True},
    {"fee_units": True}, {"public_key": "0" * 64},
])
def test_rehashed_forgery(funded, change):
    chain, a, b = funded
    tx = replace(Transaction.create_signed(a, b.address, 1, 0), **change)
    data = asdict(tx)
    data.pop("tx_id")
    forged = replace(tx, tx_id=digest(data))
    assert not forged.verify()
    with pytest.raises(ValueError):
        chain.add_transaction(forged)
    assert not chain.pending


@pytest.mark.parametrize("case", ["missing", "extra", "excess", "early", "fields", "id"])
def test_remined_invalid_block(funded, case):
    chain, a, b = funded
    block = chain.blocks[1]
    if case == "missing":
        block.transactions.clear()
    elif case == "extra":
        block.transactions.append(block.transactions[0].copy())
    elif case == "excess":
        block.transactions[0] = coinbase(a.address, 1, 50 * UNIT + 1)
    elif case == "early":
        block.transactions.insert(0, asdict(Transaction.create_signed(a, b.address, 1, 0)))
        block.transactions[-1] = coinbase(a.address, 1, 50 * UNIT + 1)
    elif case == "fields":
        block.transactions[0]["unexpected"] = 1
    else:
        block.transactions[0]["tx_id"] = "0" * 64
    block.mine(1)
    assert not chain.validate_chain()[0]


def test_failed_mining_preserves_pool(funded):
    chain, a, b = funded
    chain.add_transaction(Transaction.create_signed(a, b.address, 1, 0))
    before = deepcopy(chain.pending)
    with pytest.raises(ValueError):
        chain.mine_pending("bad")
    assert len(chain.blocks) == 2 and chain.pending == before
    chain.pending[0]["extra"] = True
    with pytest.raises(ValueError):
        chain.mine_pending(b.address)
    assert len(chain.blocks) == 2 and chain.pending[0]["extra"]


def test_self_transfer(funded):
    _, a, _ = funded
    with pytest.raises(ValueError):
        Transaction.create_signed(a, a.address, 1, 0)


def test_forged_confirmed_transfer(funded):
    chain, a, b = funded
    chain.add_transaction(Transaction.create_signed(a, b.address, 1, 0))
    chain.mine_pending(b.address)
    block = chain.blocks[-1]
    tx = block.transactions[0]
    tx["amount_units"] = 2
    del tx["tx_id"]
    tx["tx_id"] = digest(tx)
    block.mine(1)
    valid, reason = chain.validate_chain()
    assert not valid and "signature" in reason


@pytest.mark.parametrize("amount", [0, -1, True, 1.5])
def test_invalid_units(funded, amount):
    _, a, b = funded
    with pytest.raises(ValueError):
        Transaction.create_signed(a, b.address, amount, 0)
