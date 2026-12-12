"""Structural checks use synthetic payloads, without wallets or funds."""

import pytest

from core.block import canonical_json
from core.blockchain import Blockchain, genesis


@pytest.fixture
def chain() -> Blockchain:
    ledger = Blockchain(test_difficulty=1)
    ledger.mine_block([{"amount_units": 10}])
    ledger.mine_block()
    return ledger


def test_canonical_encoding() -> None:
    assert canonical_json({"z": "₹", "a": 1}) == b'{"a":1,"z":"\\u20b9"}'
    block = genesis()
    block.transactions = [{"a": 1, "b": 2}, {}]
    digest = block.calculate_hash()
    block.transactions[0] = {"b": 2, "a": 1}
    assert block.calculate_hash() == digest
    block.transactions.reverse()
    assert block.calculate_hash() != digest


def test_genesis_vector() -> None:
    assert Blockchain().blocks == [genesis()]
    assert genesis().hash == "4ed8fdbd76c20d72b884ffa64f0a02e26f1cdd20af6b2de78bcfce0250e31f36"


def test_missing_or_rewritten_genesis() -> None:
    ledger = Blockchain()
    first = ledger.blocks[0]
    first.nonce = 1
    first.hash = first.calculate_hash()
    assert not ledger.validate_chain()[0]
    ledger.blocks.clear()
    assert not ledger.validate_chain()[0]


def test_main_ledger_mining() -> None:
    ledger = Blockchain()
    payload = [{"amount_units": 2}]
    stats = ledger.mine_block(payload)
    payload[0]["amount_units"] = 3
    first, mined = ledger.blocks
    assert mined.previous_hash == first.hash
    assert mined.difficulty == 3 and mined.hash.startswith("000")
    assert stats.attempts == mined.nonce + 1
    assert stats.elapsed_seconds >= 0
    assert ledger.validate_chain()[0]
    mined.mine(1)
    assert "difficulty" in ledger.validate_chain()[1]


@pytest.mark.parametrize(("field", "value", "reason"), [
    ("index", True, "index"),
    ("index", 4, "index"),
    ("nonce", -1, "nonce"),
    ("nonce", False, "nonce"),
    ("difficulty", True, "difficulty"),
    ("timestamp", "2026-01-01T00:00:00", "timestamp"),
    ("transactions", {}, "transaction list"),
    ("hash", "f" * 64, "Hash mismatch"),
])
def test_invalid_fields(chain: Blockchain, field: str, value: object, reason: str) -> None:
    setattr(chain.blocks[1], field, value)
    valid, message = chain.validate_chain()
    assert not valid and reason in message


def test_tampering_and_remining(chain: Blockchain) -> None:
    middle = chain.blocks[1]
    middle.transactions[0]["amount_units"] = 11
    with pytest.raises(ValueError, match="Hash mismatch"):
        chain.mine_block()
    assert len(chain.blocks) == 3
    middle.mine(1)
    assert "Block 2 - Broken previous hash link" == chain.validate_chain()[1]


def test_recomputed_hash_without_work(chain: Blockchain) -> None:
    tip = chain.blocks[-1]
    while tip.hash.startswith("0"):
        tip.nonce += 1
        tip.hash = tip.calculate_hash()
    assert "Proof of Work" in chain.validate_chain()[1]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_payload_rejected(chain: Blockchain, value: float) -> None:
    with pytest.raises(ValueError):
        chain.mine_block([{"sample": value}])
    assert len(chain.blocks) == 3
    assert chain.validate_chain()[0]


def test_invalid_candidate_never_committed(chain: Blockchain) -> None:
    with pytest.raises(ValueError, match="transaction list"):
        chain.mine_block(["bad"])  # type: ignore[list-item]
    assert len(chain.blocks) == 3
