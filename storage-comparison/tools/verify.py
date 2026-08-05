from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main() -> None:
    failures: list[str] = []
    manifest = ROOT / "MANIFEST.sha256"
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, relative = line.split("  ", 1)
        path = ROOT / relative
        if not path.is_file():
            failures.append(f"missing: {relative}")
            continue
        actual = digest(path)
        if actual != expected:
            failures.append(f"hash mismatch: {relative}")
    report = json.loads((ROOT / "artifacts" / "report.json").read_text(encoding="utf-8"))
    expected_counts = {
        "conversations": 1301,
        "turns": 63935,
        "fragments": 12073,
        "embeddings": 12073,
    }
    for key, expected in expected_counts.items():
        actual = report["counts"].get(key)
        if actual != expected:
            failures.append(f"report count {key}: {actual} != {expected}")
    if report.get("cva_bytes") != 112359916:
        failures.append("unexpected CVA byte count")
    if report.get("vectors_included") is not True or report.get("history_included") is not False:
        failures.append("unexpected benchmark profile")
    if failures:
        raise SystemExit("verification failed:\n- " + "\n- ".join(failures))
    print("storage comparison package verified")


if __name__ == "__main__":
    main()
