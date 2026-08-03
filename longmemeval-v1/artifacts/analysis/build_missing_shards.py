import json
import shutil
import sys
from collections import Counter
from pathlib import Path

if len(sys.argv) != 5:
    raise SystemExit('usage: build_missing_shards.py <run_root> <prepared_source> <target_prefix> <shards>')
run_root = Path(sys.argv[1])
source = Path(sys.argv[2])
target_prefix = Path(sys.argv[3])
shard_count = int(sys.argv[4])
manifest = json.loads((source / 'private' / 'manifest.json').read_text(encoding='utf-8'))
completed_ordinals = {int(path.stem) for path in (run_root / 'results').glob('*.json')}
missing_cases = [item for item in manifest['cases'] if int(item['ordinal']) not in completed_ordinals]
shards = [[] for _ in range(shard_count)]
for index, case in enumerate(missing_cases):
    shards[index % shard_count].append(case)
outputs = []
for shard_index, cases in enumerate(shards, start=1):
    target = Path(f'{target_prefix}-{shard_index:02d}')
    if target.exists():
        shutil.rmtree(target)
    (target / 'reader').mkdir(parents=True)
    (target / 'private').mkdir(parents=True)
    shard_manifest = dict(manifest)
    shard_manifest['cases'] = cases
    shard_manifest['instances'] = len(cases)
    shard_manifest['sessions'] = sum(item['sessions'] for item in cases)
    shard_manifest['turns'] = sum(item['turns'] for item in cases)
    shard_manifest['question_types'] = dict(Counter(item['question_type'] for item in cases))
    (target / 'private' / 'manifest.json').write_text(json.dumps(shard_manifest, indent=2) + '\n', encoding='utf-8')
    if (source / 'private' / 'audit.json').exists():
        shutil.copy2(source / 'private' / 'audit.json', target / 'private' / 'audit.json')
    ordinals = []
    for case in cases:
        ordinal = int(case['ordinal'])
        key = f'{ordinal:06d}'
        ordinals.append(ordinal)
        shutil.copytree(source / 'reader' / key, target / 'reader' / key)
        shutil.copytree(source / 'private' / key, target / 'private' / key)
    outputs.append({'target': str(target), 'count': len(cases), 'first': min(ordinals) if ordinals else None, 'last': max(ordinals) if ordinals else None, 'ordinals': ordinals})
print(json.dumps({'existing_results': len(completed_ordinals), 'missing': len(missing_cases), 'shards': outputs}, indent=2))
