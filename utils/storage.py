"""Validated, single-writer storage for the local simulator."""
import json
import os
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.block import Block
from core.blockchain import Blockchain
from core.transaction import CHAIN_ID
from core.wallet import Wallet

DATA = Path(__file__).resolve().parents[1] / "data"


def _unique(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def _decode(state: dict, keys: list) -> tuple[Blockchain, list[Wallet]]:
    """Rebuild under production difficulty and verify the original digests."""
    if (not isinstance(state, dict)
            or set(state) != {"schema_version", "chain_id", "blocks", "pending"}
            or type(state["schema_version"]) is not int or state["schema_version"] != 1
            or state["chain_id"] != CHAIN_ID
            or not all(isinstance(x, list) for x in (state["blocks"], state["pending"], keys))):
        raise ValueError("Invalid ledger schema or chain ID")
    ledger = Blockchain()
    ledger.blocks = []
    for record in state["blocks"]:
        if not isinstance(record, dict) or set(record) != set(Block.__dataclass_fields__):
            raise ValueError("Invalid block fields")
        fields = record.copy()
        stored_hash = fields.pop("hash")
        block = Block(**fields)
        if block.hash != stored_hash:
            raise ValueError("Stored block hash mismatch")
        ledger.blocks.append(block)
    ledger.pending = state["pending"]
    ledger.validate_pending()
    wallets = []
    seen = set()
    for row in keys:
        wallet = Wallet(**row)
        private = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(wallet.private_key))
        public = private.public_key().public_bytes_raw()
        if (not isinstance(wallet.label, str) or not wallet.label.strip()
                or wallet.public_key != public.hex() or wallet.address != sha256(public).hexdigest()
                or wallet.address in seen):
            raise ValueError("Invalid or duplicate wallet")
        seen.add(wallet.address)
        wallets.append(wallet)
    return ledger, wallets


def _read(directory: Path) -> tuple[Blockchain, list[Wallet]] | None:
    paths = [directory / "blockchain.json", directory / "wallets.local.json"]
    if not any(path.exists() for path in paths):
        return None
    if not all(path.is_file() for path in paths):
        raise ValueError("Incomplete data files. Restore the missing file.")
    try:
        state, keys = [json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=_unique)
                       for p in paths]
        return _decode(state, keys)
    except (TypeError, ValueError, RecursionError, OverflowError) as exc:
        raise ValueError("Ledger or wallet validation failed. Check the local files.") from exc



def _atomic(path: Path, value: object) -> None:
    """Close the temporary file before replacing its destination on Windows."""
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        name = Path(temp.name)
    try:
        name.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def save_state(ledger: Blockchain, wallets: list[Wallet], directory: Path = DATA) -> None:
    """Reject damaged existing files and validate the proposed state before writing."""
    previous = _read(directory)
    state = dict(schema_version=1, chain_id=CHAIN_ID,
                 blocks=[asdict(block) for block in ledger.blocks], pending=ledger.pending)
    keys = [asdict(wallet) for wallet in wallets]
    _decode(state, keys)
    directory.mkdir(parents=True, exist_ok=True)
    if previous is None or previous[1] != wallets:
        _atomic(directory / "wallets.local.json", keys)
    if previous is None or (previous[0].blocks != ledger.blocks or previous[0].pending != ledger.pending):
        _atomic(directory / "blockchain.json", state)


def load_state(directory: Path = DATA) -> tuple[Blockchain, list[Wallet]]:
    """Initialize genesis only when neither data file exists."""
    records = _read(directory)
    if records is None:
        ledger = Blockchain()
        save_state(ledger, [], directory)
        return ledger, []
    return records
