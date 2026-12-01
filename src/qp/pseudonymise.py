from __future__ import annotations

import hashlib
import hmac
import os
import warnings
from pathlib import Path

from dotenv import load_dotenv

KEY_ENV = "SHOPFAST_PSEUDO_KEY"
PSEUDO_LEN = 16

def get_key() -> bytes:
    load_dotenv()
    key = os.environ.get(KEY_ENV)
    if not key:
        raise RuntimeError(f"{KEY_ENV} manquante dans .env : pseudonymisation impossible sans clé secrète.")
    return key.encode("utf-8")


def pseudonymise(value: object, key: bytes | None = None) -> str:
    key = key if key is not None else get_key()
    msg = str(value).strip().encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:PSEUDO_LEN]


if __name__ == "__main__":
    k = get_key()
    for cid in (10423, 11233):
        print(cid, "->", pseudonymise(cid, k))
