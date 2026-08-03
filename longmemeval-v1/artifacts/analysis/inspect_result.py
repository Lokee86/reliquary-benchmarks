import json
import sys
from pathlib import Path

for raw in sys.argv[1:]:
    path = Path(raw)
    data = json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps({
        "ordinal": data.get("ordinal"),
        "status": data.get("status"),
        "error": data.get("error"),
        "candidate_answer": data.get("candidate_answer"),
        "tool_call_count": data.get("tool_call_count"),
        "elapsed_ms": data.get("elapsed_ms"),
        "usage": data.get("usage"),
    }, ensure_ascii=False, indent=2))
