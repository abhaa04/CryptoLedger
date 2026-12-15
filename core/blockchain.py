"""Reconstruct account state from verified blocks on every operation."""
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta

from core.block import Block, MiningStats, canonical_json
from core.tokenomics import block_reward
from core.transaction import Transaction, coinbase

DIFFICULTY = 3


def genesis() -> Block:
    """Every independent chain starts from the same zero-supply block."""
    return Block(0, "1970-01-01T00:00:00Z", "0" * 64)



@dataclass
class _Accounts:
    balances: dict[str, int] = field(default_factory=dict)
    nonces: dict[str, int] = field(default_factory=dict)
    ids: set[str] = field(default_factory=set)
    issued: int = 0

    def credit(self, address: str, amount: int) -> None:
        self.balances[address] = self.balances.get(address, 0) + amount

    def transfer(self, data: dict, *, pending: bool) -> int:
        try:
            tx = Transaction(**data)
        except TypeError as exc:
            raise ValueError("Malformed transfer") from exc
        if not tx.verify():
            raise ValueError("Invalid transfer fields, ID or signature")
        if tx.tx_id in self.ids:
            raise ValueError("Duplicate transaction")
        if tx.nonce != self.nonces.get(tx.sender, 0):
            raise ValueError("Incorrect sender nonce")
        debit = tx.amount_units + tx.fee_units
        if debit > self.balances.get(tx.sender, 0):
            raise ValueError("Insufficient funds including fee")
        self.credit(tx.sender, -debit)
        if not pending:
            self.credit(tx.recipient, tx.amount_units)
        self.nonces[tx.sender] = tx.nonce + 1
        self.ids.add(tx.tx_id)
        return tx.fee_units

    def apply(self, block: Block) -> None:
        """Only issuance increases supply. Fees return to circulation."""
        if not block.transactions:
            raise ValueError("Missing coinbase")
        *transfers, payment = block.transactions
        fees = sum(self.transfer(tx, pending=False) for tx in transfers)
        reward = block_reward(block.index, self.issued)
        expected = coinbase(payment.get("recipient"), block.index, reward + fees)
        if canonical_json(payment) != canonical_json(expected):
            raise ValueError("Invalid coinbase or reward")
        self.credit(expected["recipient"], reward + fees)
        self.ids.add(expected["tx_id"])
        self.issued += reward


class Blockchain:
    def __init__(self, *, test_difficulty: int | None = None) -> None:
        """Only isolated tests should opt into a reduced target."""
        if test_difficulty is not None and (
            type(test_difficulty) is not int or test_difficulty not in (1, 2)
        ):
            raise ValueError("Test difficulty must be 1 or 2")
        self._difficulty = test_difficulty or DIFFICULTY
        self.blocks = [genesis()]
        self.pending: list[dict] = []

    def _replay(self) -> _Accounts:
        valid, reason = self._validate_structure()
        if not valid:
            raise ValueError(reason)
        accounts = _Accounts()
        for block in self.blocks[1:]:
            try:
                accounts.apply(block)
            except ValueError as exc:
                raise ValueError(f"Block {block.index} - {exc}") from exc
        return accounts

    def validate_chain(self) -> tuple[bool, str]:
        try:
            self._replay()
        except ValueError as exc:
            return False, str(exc)
        return True, "Chain valid"

    def _reserved(self) -> _Accounts:
        accounts = self._replay()
        for data in self.pending:
            accounts.transfer(data, pending=True)
        return accounts

    def validate_pending(self) -> None:
        """Raise on invalid confirmed history or pending reservations."""
        self._reserved()

    def get_balance(self, address: str) -> int:
        return self._replay().balances.get(address, 0)

    def get_available_balance(self, address: str) -> int:
        return self._reserved().balances.get(address, 0)

    def get_next_nonce(self, address: str) -> int:
        """Include pending transfers so queued signatures have distinct nonces."""
        return self._reserved().nonces.get(address, 0)

    def add_transaction(self, tx: Transaction) -> None:
        if not isinstance(tx, Transaction):
            raise ValueError("Only signed transfers can enter the pool")
        data = asdict(tx)
        self._reserved().transfer(data, pending=True)
        self.pending.append(data)

    def mine_pending(self, miner_address: str) -> MiningStats:
        """Validate reservations, then replay the proposed block before commit."""
        accounts = self._reserved()
        height = len(self.blocks)
        transfers = deepcopy(self.pending)
        fees = sum(tx["fee_units"] for tx in transfers)
        reward = block_reward(height, accounts.issued)
        transfers.append(coinbase(miner_address, height, reward + fees))
        candidate = Block(height, datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                          self.blocks[-1].hash, transfers)
        stats = candidate.mine(self._difficulty)
        error = self._block_error(candidate, height)
        if error:
            raise ValueError(error)
        self._replay().apply(candidate)
        self.blocks.append(candidate)
        self.pending.clear()
        return stats

    def _validate_structure(self) -> tuple[bool, str]:
        """Return the first structural failure with its position."""
        if not self.blocks:
            return False, "Missing genesis"
        expected = genesis()
        first = self.blocks[0]
        try:
            # Rehash too, since Python equality considers False equal to 0.
            if not isinstance(first, Block) or first != expected or first.calculate_hash() != expected.hash:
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
