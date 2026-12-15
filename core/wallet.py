"""Local plaintext demo keys. Never use real wallet keys."""
from dataclasses import dataclass, field
from hashlib import sha256

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


@dataclass(frozen=True)
class Wallet:
    label: str
    address: str
    public_key: str
    private_key: str = field(repr=False)

    @classmethod
    def generate(cls, label: str) -> "Wallet":
        if not isinstance(label, str) or not label.strip():
            raise ValueError("Wallet label required")
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        return cls(label.strip(), sha256(public).hexdigest(), public.hex(),
                   key.private_bytes_raw().hex())

    def sign(self, payload: bytes) -> str:
        key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(self.private_key))
        return key.sign(payload).hex()
