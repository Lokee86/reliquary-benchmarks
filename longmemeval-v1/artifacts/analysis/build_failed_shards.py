import json
import shutil
import sys
from collections import Counter
from pathlib import Path

if len(sys.argv) != 6:
    raise SystemExit('usage: build_failed_shards.py <run_root> <prepared_source> <target_prefix> <shards> <attempt_label>')
run_root = Path(sys.argv[1])
source = Path(sys.argv[2])
target_prefix = Path(sys.argv[3])
shard_count = int(sys.argv[4])
attempt_label = sys.argv[5]
manifest = json.loads((source / 'private' / 'manifest.json').read_text(encoding='utf-8'))
failed_ordinals = []
for result_path in sorted((run_root / 'results').glob('*.json')):
    result = json.loads(result_path.read_text(encoding='utf-8'))
    if result.get('status') != 'completed':
        failed_ordinals.append(int(result.get('ordinal', result_path.stem)))
case_by_ordinal = {int(item['ordinal']): item for item in manifest['cases']}
failed_cases = [case_by_ordinal[o] for o in failed_ordinals]
shards = [[] for _ in range(shard_count)]
for index, case in enumerate(failed_cases):
    shards[index % shard_count].append(case)
outputs = []
for shard_index, cases in enumerate(shards, start=1):
    target = Path(f'{target_prefix}-{attempt_label}-{shard_index:02d}')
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
    outputs.append({'target': str(target), 'count': len(cases), 'ordinals': ordinals})
print(json.dumps({'failed_count': len(failed_ordinals), 'shards': outputs}, indent=2))
