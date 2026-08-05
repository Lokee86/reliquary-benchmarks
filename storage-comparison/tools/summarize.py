from __future__ import annotations

import json
from pathlib import Path

report = json.loads((Path(__file__).resolve().parents[1] / "artifacts" / "report.json").read_text(encoding="utf-8"))
cva = report["cva_bytes"]
sqlite = report["sqlite"]["file_bytes"]
postgres = report["postgres"]["database_bytes"]
print(f"CVA: {cva / 1024 / 1024:.2f} MiB")
print(f"SQLite: {sqlite / 1024 / 1024:.2f} MiB ({sqlite / cva:.2f}x CVA)")
print(f"PostgreSQL: {postgres / 1024 / 1024:.2f} MiB ({postgres / cva:.2f}x CVA)")
print(f"SQLite/PostgreSQL: {sqlite / postgres:.2f}x")
