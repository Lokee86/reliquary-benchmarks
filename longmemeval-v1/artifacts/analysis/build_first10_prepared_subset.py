import json
import shutil
from collections import Counter
from pathlib import Path

source = Path('.go-test-tmp/longmemeval-prepared/s-98d7416c')
target = Path('.go-test-tmp/longmemeval-prepared/s-98d7416c-first10')
if target.exists():
    shutil.rmtree(target)
(target / 'reader').mkdir(parents=True)
(target / 'private').mkdir(parents=True)
manifest = json.loads((source / 'private' / 'manifest.json').read_text(encoding='utf-8'))
cases = manifest['cases'][:10]
manifest['cases'] = cases
manifest['instances'] = len(cases)
manifest['sessions'] = sum(item['sessions'] for item in cases)
manifest['turns'] = sum(item['turns'] for item in cases)
manifest['question_types'] = dict(Counter(item['question_type'] for item in cases))
(target / 'private' / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
if (source / 'private' / 'audit.json').exists():
    shutil.copy2(source / 'private' / 'audit.json', target / 'private' / 'audit.json')
for ordinal in range(1, 11):
    key = f'{ordinal:06d}'
    shutil.copytree(source / 'reader' / key, target / 'reader' / key)
    shutil.copytree(source / 'private' / key, target / 'private' / key)
print(json.dumps({'target': str(target), 'cases': len(cases), 'sessions': manifest['sessions'], 'turns': manifest['turns']}))
