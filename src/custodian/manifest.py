from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT_DIR / "data" / "raw"
DBT_MODELS_DIR = ROOT_DIR / "dbt" / "models"
TRAINING_CSV = ROOT_DIR / "data" / "processed" / "training_set.csv"
MANIFEST_PATH = ROOT_DIR / "data" / "manifests" / "training_set.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_directory(directory: Path) -> dict[str, str]:
    hashes = {}
    for file_path in sorted(directory.rglob("*")):
        if file_path.is_file():
            rel = file_path.relative_to(ROOT_DIR).as_posix()
            hashes[rel] = sha256_file(file_path)
    return hashes


def build_manifest() -> dict:
    if not TRAINING_CSV.exists():
        raise FileNotFoundError(f"Training set introuvable : {TRAINING_CSV}")

    return {
        "parameters": {
            "train_ref_date": "2025-11-12",
            "scoring_ref_date": "2026-11-12",
            "random_seed": 42,
        },
        "raw_data_sha256": sha256_directory(RAW_DIR),
        "dbt_code_sha256": sha256_directory(DBT_MODELS_DIR),
        "training_set_sha256": sha256_file(TRAINING_CSV),
        "python_code_sha256": {
        "src/custodian/export_training_set.py": sha256_file(ROOT_DIR / "src" / "custodian" / "export_training_set.py"),
        "src/qp/pseudonymise.py": sha256_file(ROOT_DIR / "src" / "qp" / "pseudonymise.py"),
},
    }


def main() -> None:
    manifest = build_manifest()
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Manifest written to {MANIFEST_PATH}")
    print(f"training_set_sha256 = {manifest['training_set_sha256']}")



if __name__ == "__main__":
    main()