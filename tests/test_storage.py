"""Persistence tests always use an isolated local directory."""
import json

import pytest

from core.transaction import Transaction
from core.wallet import Wallet
from utils import storage


def test_round_trip(tmp_path):
    ledger, wallets = storage.load_state(tmp_path)
    assert len(ledger.blocks) == 1 and not wallets
    alice, bob = Wallet.generate("Alice"), Wallet.generate("Bob")
    ledger.mine_pending(alice.address)
    ledger.add_transaction(Transaction.create_signed(alice, bob.address, 50, 0))
    storage.save_state(ledger, [alice, bob], tmp_path)
    restored, keys = storage.load_state(tmp_path)
    assert keys == [alice, bob]
    assert restored.blocks == ledger.blocks and restored.pending == ledger.pending
    assert alice.private_key not in (tmp_path / "blockchain.json").read_text()
    restored.mine_pending(bob.address)
    storage.save_state(restored, keys, tmp_path)
    assert storage.load_state(tmp_path)[0].get_next_nonce(alice.address) == 1


@pytest.mark.parametrize("damage", ["hash", "pending", "schema", "key", "missing", "syntax", "duplicate"])
def test_corruption_blocks_writes(tmp_path, damage):
    ledger, _ = storage.load_state(tmp_path)
    wallets = [Wallet.generate("test")]
    storage.save_state(ledger, wallets, tmp_path)
    path = tmp_path / "blockchain.json"
    keys = tmp_path / "wallets.local.json"
    data = json.loads(path.read_text())
    if damage == "hash":
        data["blocks"][0]["hash"] = "0" * 64
    elif damage == "pending":
        data["pending"] = [{"type": "coinbase"}]
    elif damage == "schema":
        data["schema_version"] = True
    elif damage == "key":
        rows = json.loads(keys.read_text())
        rows[0]["address"] = "f" * 64
        keys.write_text(json.dumps(rows))
    elif damage == "missing":
        keys.unlink()
    path.write_text({"syntax": "{", "duplicate": '{"a":1,"a":2}'}.get(damage, json.dumps(data)))
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError):
        storage.load_state(tmp_path)
    with pytest.raises(ValueError):
        storage.save_state(ledger, wallets, tmp_path)
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


def test_atomic_failure(tmp_path, monkeypatch):
    ledger, wallets = storage.load_state(tmp_path)
    ledger.mine_pending("a" * 64)

    def fail(*args):
        raise OSError("Simulated write failure")

    monkeypatch.setattr(storage.os, "replace", fail)
    with pytest.raises(OSError):
        storage.save_state(ledger, wallets, tmp_path)
    assert len(storage.load_state(tmp_path)[0].blocks) == 1
    assert len(list(tmp_path.iterdir())) == 2
