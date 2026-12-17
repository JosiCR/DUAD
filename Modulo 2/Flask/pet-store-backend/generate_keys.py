"""Generates the RSA key pair used to sign the JWT tokens.

Run it once:  python generate_keys.py
The keys/ folder is in .gitignore, so the private key is never committed.
"""

from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

KEYS_DIRECTORY = Path(__file__).resolve().parent / "keys"


def generate_key_pair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    return private_pem.decode("utf-8"), public_pem.decode("utf-8")


if __name__ == "__main__":
    if (KEYS_DIRECTORY / "private.pem").exists():
        print("Keys already exist in keys/. Delete them first to create new ones.")
    else:
        private_pem, public_pem = generate_key_pair()
        KEYS_DIRECTORY.mkdir(exist_ok=True)
        (KEYS_DIRECTORY / "private.pem").write_text(private_pem, encoding="utf-8")
        (KEYS_DIRECTORY / "public.pem").write_text(public_pem, encoding="utf-8")
        print("RSA keys generated successfully in keys/")
