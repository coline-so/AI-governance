from __future__ import annotations

import json
import sys

from src.custodian.export_training_set import main as export_main
from src.custodian.manifest import MANIFEST_PATH, TRAINING_CSV, sha256_file


def verify() -> bool:
    if not MANIFEST_PATH.exists():
        print(f"ERROR: Manifest missing at {MANIFEST_PATH}", file=sys.stderr)
        return False

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        expected_manifest = json.load(f)

    expected_hash = expected_manifest["training_set_sha256"]

    export_main()

    actual_hash = sha256_file(TRAINING_CSV)
    print(f"Expected SHA-256 : {expected_hash}")
    print(f"Rebuilt  SHA-256 : {actual_hash}")

    if actual_hash != expected_hash:
        print("FAIL: Rebuilt training set hash does NOT match manifest!", file=sys.stderr)
        return False

    print("PASS: Rebuilt training set is bit-for-bit identical to manifest.")
    return True


if __name__ == "__main__":
    sys.exit(0 if verify() else 1)