import json
import sys
from pathlib import Path

if len(sys.argv) != 5:
    raise SystemExit("usage: build_grading_batch.py <start> <end> <run_root> <output>")
start, end = int(sys.argv[1]), int(sys.argv[2])
run_root = Path(sys.argv[3])
output = Path(sys.argv[4])
prepared = Path('.go-test-tmp/longmemeval-prepared/s-98d7416c')
items = []
missing = []
for ordinal in range(start, end + 1):
    key = f'{ordinal:06d}'
    case_path = prepared / 'private' / key / 'case.json'
    result_path = run_root / 'results' / f'{key}.json'
    if not result_path.exists():
        missing.append(key)
        continue
    case = json.loads(case_path.read_text(encoding='utf-8'))
    result = json.loads(result_path.read_text(encoding='utf-8'))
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
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'written': len(items), 'missing': missing, 'output': str(output)}))
