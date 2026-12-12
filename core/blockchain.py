"""In-memory structural ledger. Payloads have no monetary effect."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta

from core.block import Block, MiningStats

DIFFICULTY = 3


def genesis() -> Block:
    """Every independent chain starts from the same zero-supply block."""
    return Block(0, "1970-01-01T00:00:00Z", "0" * 64)


class Blockchain:
    def __init__(self, *, test_difficulty: int | None = None) -> None:
        """Only isolated tests should opt into a reduced target."""
        if test_difficulty is not None and (
            type(test_difficulty) is not int or test_difficulty not in (1, 2)
        ):
            raise ValueError("Test difficulty must be 1 or 2")
        self._difficulty = test_difficulty or DIFFICULTY
        self.blocks = [genesis()]

    def mine_block(self, transactions: list[dict[str, object]] | None = None) -> MiningStats:
        """Mine a snapshot and commit only after structural validation."""
        valid, reason = self.validate_chain()
        if not valid:
            raise ValueError(reason)
        candidate = Block(
            index=len(self.blocks),
            timestamp=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            previous_hash=self.blocks[-1].hash,
            transactions=[] if transactions is None else deepcopy(transactions),
        )
        stats = candidate.mine(self._difficulty)
        error = self._block_error(candidate, len(self.blocks))
        if error:
            raise ValueError(error)
        self.blocks.append(candidate)
        return stats

    def validate_chain(self) -> tuple[bool, str]:
        """Return the first structural failure with its position."""
        if not self.blocks:
            return False, "Missing genesis"
        expected = genesis()
        first = self.blocks[0]
        try:
            # Rehash too, since Python equality considers False equal to 0.
            if first != expected or first.calculate_hash() != expected.hash:
                return False, "Invalid genesis"
        except (TypeError, ValueError, RecursionError):
            return False, "Invalid genesis"
        for index in range(1, len(self.blocks)):
            error = self._block_error(self.blocks[index], index)
            if error:
                return False, f"Block {index} - {error}"
        return True, "Structure valid"

    def _block_error(self, block: Block, index: int) -> str | None:
        """Check the configured target independently of the block's claim."""
        if not isinstance(block, Block) or type(block.index) is not int or block.index != index:
            return "Invalid index or block"
        if block.previous_hash != self.blocks[index - 1].hash:
            return "Broken previous hash link"
        if type(block.difficulty) is not int or block.difficulty != self._difficulty:
            return "Invalid difficulty"
        if type(block.nonce) is not int or block.nonce < 0:
            return "Invalid nonce"
        try:
            timestamp = datetime.fromisoformat(block.timestamp)
            if "T" not in block.timestamp or timestamp.utcoffset() != timedelta(0):
                return "Expected UTC timestamp"
        except (TypeError, ValueError):
            return "Invalid timestamp"
        if not isinstance(block.transactions, list) or not all(
            isinstance(tx, dict) for tx in block.transactions
        ):
            return "Invalid transaction list"
        try:
            if block.hash != block.calculate_hash():
                return "Hash mismatch"
        except (TypeError, ValueError, RecursionError):
            return "Invalid JSON payload"
        if not block.hash.startswith("0" * self._difficulty):
            return "Invalid Proof of Work"
        return None
