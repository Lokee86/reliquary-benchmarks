import json
import sys
from pathlib import Path

if len(sys.argv) != 5:
    raise SystemExit('usage: build_semantic_miss_review.py <run_root> <prepared_root> <grading_dir> <output>')
run_root = Path(sys.argv[1])
prepared = Path(sys.argv[2])
grading_dir = Path(sys.argv[3])
output = Path(sys.argv[4])
files = []
for path in grading_dir.glob('*.json'):
    if path.name.endswith('.summary.json') or path.name.startswith('input-'):
        continue
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        continue
    if isinstance(payload, list) and (not payload or isinstance(payload[0], dict)) and all(isinstance(x, dict) for x in payload):
        if payload and 'verdict' in payload[0]:
            priority = 1 if ('retry' in path.name or 'final' in path.name or 'manual' in path.name) else 0
            files.append((priority, path.name, payload))
files.sort(key=lambda x: (x[0], x[1]))
judgments = {}
for _, _, payload in files:
    for item in payload:
        judgments[int(item['ordinal'])] = item
judgments[13] = {'ordinal': 13, 'verdict': 'correct'}
items = []
for ordinal, judgment in sorted(judgments.items()):
    if judgment.get('verdict') != 'incorrect':
        continue
    key = f'{ordinal:06d}'
    result_path = run_root / 'results' / f'{key}.json'
    if not result_path.exists():
        continue
    result = json.loads(result_path.read_text(encoding='utf-8'))
    if result.get('status') != 'completed':
        continue
    case = json.loads((prepared / 'private' / key / 'case.json').read_text(encoding='utf-8'))
    items.append({
        'ordinal': ordinal,
        'question_id': case['question_id'],
        'question_type': case['question_type'],
        'question_date': case['question_date'],
        'question': case['question'],
        'expected_answer': case['answer'],
        'candidate_answer': result.get('candidate_answer', ''),
        'preliminary_rationale': judgment.get('rationale', ''),
    })
output.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'count': len(items), 'ordinals': [x['ordinal'] for x in items], 'output': str(output)}))
