import json
import sys
from pathlib import Path

if len(sys.argv) != 5:
    raise SystemExit('usage: build_newly_recovered_grading_input.py <previous_effective> <current_effective> <prepared_root> <output>')
previous = Path(sys.argv[1])
current = Path(sys.argv[2])
prepared = Path(sys.argv[3])
output = Path(sys.argv[4])
items = []
for path in sorted((current / 'results').glob('*.json')):
    current_result = json.loads(path.read_text(encoding='utf-8'))
    if current_result.get('status') != 'completed':
        continue
    previous_path = previous / 'results' / path.name
    previous_status = None
    if previous_path.exists():
        previous_status = json.loads(previous_path.read_text(encoding='utf-8')).get('status')
    if previous_status == 'completed':
        continue
    ordinal = int(current_result.get('ordinal', path.stem))
    key = f'{ordinal:06d}'
    case = json.loads((prepared / 'private' / key / 'case.json').read_text(encoding='utf-8'))
    items.append({
        'ordinal': ordinal,
        'question_id': case['question_id'],
        'question_type': case['question_type'],
        'question_date': case['question_date'],
        'question': case['question'],
        'expected_answer': case['answer'],
        'candidate_answer': current_result.get('candidate_answer', ''),
        'status': current_result.get('status', ''),
        'error': current_result.get('error', ''),
    })
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'count': len(items), 'ordinals': [item['ordinal'] for item in items], 'output': str(output)}))
