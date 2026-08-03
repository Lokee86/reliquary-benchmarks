import json
import sys
from pathlib import Path

if len(sys.argv) != 5:
    raise SystemExit('usage: build_next_ungraded.py <run_root> <prepared_root> <limit> <output>')
run_root = Path(sys.argv[1])
prepared = Path(sys.argv[2])
limit = int(sys.argv[3])
output = Path(sys.argv[4])
graded = set()
for path in (run_root / 'grading').glob('batch-*.json'):
    if path.name.endswith('.summary.json'):
        continue
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        continue
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and 'ordinal' in item:
                graded.add(int(item['ordinal']))
items = []
for result_path in sorted((run_root / 'results').glob('*.json')):
    result = json.loads(result_path.read_text(encoding='utf-8'))
    ordinal = int(result.get('ordinal', result_path.stem))
    if ordinal in graded or result.get('status') != 'completed':
        continue
    key = f'{ordinal:06d}'
    case = json.loads((prepared / 'private' / key / 'case.json').read_text(encoding='utf-8'))
    items.append({
        'ordinal': ordinal,
        'question_id': case['question_id'],
        'question_type': case['question_type'],
        'question_date': case['question_date'],
        'question': case['question'],
        'expected_answer': case['answer'],
        'candidate_answer': result.get('candidate_answer', ''),
        'status': result.get('status', ''),
        'error': result.get('error', ''),
    })
    if len(items) >= limit:
        break
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'graded_count': len(graded), 'selected_count': len(items), 'ordinals': [item['ordinal'] for item in items], 'output': str(output)}))
