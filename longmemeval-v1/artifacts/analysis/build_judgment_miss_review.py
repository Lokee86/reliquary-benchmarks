import json
import sys
from pathlib import Path

if len(sys.argv) != 4:
    raise SystemExit('usage: build_judgment_miss_review.py <input_file> <judgment_file> <output>')
items = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
judgments = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))
by_ordinal = {int(item['ordinal']): item for item in items}
out = []
for judgment in judgments:
    if judgment.get('verdict') != 'incorrect':
        continue
    ordinal = int(judgment['ordinal'])
    item = dict(by_ordinal[ordinal])
    item['preliminary_rationale'] = judgment.get('rationale', '')
    out.append(item)
Path(sys.argv[3]).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'count': len(out), 'ordinals': [item['ordinal'] for item in out], 'output': sys.argv[3]}))
