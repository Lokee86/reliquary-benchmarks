import json
import sys
from pathlib import Path

if len(sys.argv) != 5:
    raise SystemExit('usage: build_recovered_grading_input.py <original_run> <effective_run> <prepared_root> <output>')
original = Path(sys.argv[1])
effective = Path(sys.argv[2])
prepared = Path(sys.argv[3])
output = Path(sys.argv[4])
items = []
for result_path in sorted((effective / 'results').glob('*.json')):
    result = json.loads(result_path.read_text(encoding='utf-8'))
    ordinal = int(result.get('ordinal', result_path.stem))
    if result.get('status') != 'completed':
        continue
    original_path = original / 'results' / result_path.name
    original_status = None
    original_error = ''
    if original_path.exists():
        original_result = json.loads(original_path.read_text(encoding='utf-8'))
        original_status = original_result.get('status')
        original_error = original_result.get('error', '')
    if original_status == 'completed':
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
        'original_status': original_status,
        'original_error': original_error,
    })
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'recovered_count': len(items), 'ordinals': [item['ordinal'] for item in items], 'output': str(output)}))
