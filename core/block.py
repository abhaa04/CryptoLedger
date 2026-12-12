"""Canonical block encoding and CPU Proof of Work."""

import json
from dataclasses import dataclass, field
from hashlib import sha256
from time import perf_counter


def canonical_json(value: object) -> bytes:
    """Sort object keys while preserving the order of transactions."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")


@dataclass(frozen=True)
class MiningStats:
    attempts: int
    elapsed_seconds: float


@dataclass(slots=True)
class Block:
    """Keep the original digest so later edits can be detected."""

    index: int
    timestamp: str
    previous_hash: str
    transactions: list[dict[str, object]] = field(default_factory=list)
    nonce: int = 0
    difficulty: int = 0
    hash: str = field(init=False)

    def __post_init__(self) -> None:
        self.hash = self.calculate_hash()

    def calculate_hash(self) -> str:
        """Commit to every field except the digest itself."""
        payload = {
            "index": self.index,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
            "transactions": self.transactions,
            "nonce": self.nonce,
            "difficulty": self.difficulty,
        }
        return sha256(canonical_json(payload)).hexdigest()

    def mine(self, difficulty: int) -> MiningStats:
        """Search from nonce zero, counting the successful attempt too."""
        if type(difficulty) is not int or not 1 <= difficulty <= 64:
            raise ValueError("Difficulty must be an integer from 1 to 64")
        target = "0" * difficulty
        self.difficulty = difficulty
        self.nonce = 0
        start = perf_counter()
        while True:
            digest = self.calculate_hash()
            if digest.startswith(target):
                self.hash = digest
                return MiningStats(self.nonce + 1, perf_counter() - start)
            self.nonce += 1
