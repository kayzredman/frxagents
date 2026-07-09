#!/usr/bin/env python3
"""Generate VAPID keys for browser Web Push. Run once and add to .env."""
from __future__ import annotations

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid
from py_vapid.utils import b64urlencode


def main() -> None:
    vapid = Vapid()
    vapid.generate_keys()
    public_b64 = b64urlencode(
        vapid.public_key.public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )
    )
    private_pem = vapid.private_pem()
    if isinstance(private_pem, bytes):
        private_pem = private_pem.decode("utf-8")
    print("# Add to .env (private key must stay on one line or quoted):")
    print(f"VAPID_PUBLIC_KEY={public_b64}")
    print('VAPID_PRIVATE_KEY="' + private_pem.strip().replace("\n", "\\n") + '"')
    print("VAPID_CLAIMS_EMAIL=mailto:admin@frxagents.local")


if __name__ == "__main__":
    main()
