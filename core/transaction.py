"""Signed transfers and protocol-generated mining payments."""
import re
from dataclasses import asdict, dataclass
from hashlib import sha256

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from core.block import canonical_json
from core.tokenomics import calculate_fee
from core.wallet import Wallet

CHAIN_ID = "cryptoledger-local-v1"


def is_address(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch("[0-9a-f]{64}", value))


def digest(data: dict) -> str:
    return sha256(canonical_json(data)).hexdigest()


@dataclass(frozen=True)
class Transaction:
    type: str
    chain_id: str
    sender: str
    recipient: str
    amount_units: int
    fee_units: int
    nonce: int
    public_key: str
    signature: str
    tx_id: str

    @classmethod
    def create_signed(cls, wallet: Wallet, recipient: str, amount_units: int,
                      nonce: int) -> "Transaction":
        data = dict(type="transfer", chain_id=CHAIN_ID, sender=wallet.address,
                    recipient=recipient, amount_units=amount_units,
                    fee_units=calculate_fee(amount_units), nonce=nonce,
                    public_key=wallet.public_key)
        data["signature"] = wallet.sign(canonical_json(data))
        tx = cls(**data, tx_id=digest(data))
        if not tx.verify():
            raise ValueError("Invalid transfer fields or signing key")
        return tx

    def verify(self) -> bool:
        """Verify identity and signed terms independently of account state."""
        if (self.type != "transfer" or self.chain_id != CHAIN_ID
                or not is_address(self.sender) or not is_address(self.recipient)
                or self.sender == self.recipient or not is_address(self.public_key)
                or type(self.nonce) is not int or self.nonce < 0
                or type(self.fee_units) is not int
                or not isinstance(self.signature, str)
                or not re.fullmatch("[0-9a-f]{128}", self.signature)):
            return False
        try:
            public = bytes.fromhex(self.public_key)
            if sha256(public).hexdigest() != self.sender:
                return False
            if self.fee_units != calculate_fee(self.amount_units):
                return False
            data = asdict(self)
            tx_id = data.pop("tx_id")
            if tx_id != digest(data):
                return False
            signature = bytes.fromhex(data.pop("signature"))
            Ed25519PublicKey.from_public_bytes(public).verify(signature, canonical_json(data))
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False


def coinbase(recipient: str, height: int, amount_units: int) -> dict:
    """Create the final, unsigned payment for a block."""
    if not is_address(recipient):
        raise ValueError("Invalid miner address")
    data = dict(type="coinbase", recipient=recipient, height=height, amount_units=amount_units)
    return dict(data, tx_id=digest(data))
