import json
import shutil
import sys
from collections import Counter
from pathlib import Path

if len(sys.argv) != 4:
    raise SystemExit('usage: build_failed_subset.py <run_root> <prepared_source> <target>')
run_root = Path(sys.argv[1])
source = Path(sys.argv[2])
target = Path(sys.argv[3])
manifest = json.loads((source / 'private' / 'manifest.json').read_text(encoding='utf-8'))
failed = []
for result_path in sorted((run_root / 'results').glob('*.json')):
    result = json.loads(result_path.read_text(encoding='utf-8'))
    if result.get('status') != 'completed':
        failed.append(int(result['ordinal']))
case_by_ordinal = {int(item['ordinal']): item for item in manifest['cases']}
cases = [case_by_ordinal[o] for o in failed]
if target.exists():
    shutil.rmtree(target)
(target / 'reader').mkdir(parents=True)
(target / 'private').mkdir(parents=True)
manifest['cases'] = cases
manifest['instances'] = len(cases)
manifest['sessions'] = sum(item['sessions'] for item in cases)
manifest['turns'] = sum(item['turns'] for item in cases)
manifest['question_types'] = dict(Counter(item['question_type'] for item in cases))
(target / 'private' / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
for ordinal in failed:
    key = f'{ordinal:06d}'
    shutil.copytree(source / 'reader' / key, target / 'reader' / key)
    shutil.copytree(source / 'private' / key, target / 'private' / key)
print(json.dumps({'target': str(target), 'failed_count': len(failed), 'failed_ordinals': failed}))
