import json
import shutil
import sys
from pathlib import Path

if len(sys.argv) < 3:
    raise SystemExit('usage: merge_shard_results.py <target_run_root> <source_run_root>...')
target = Path(sys.argv[1])
(target / 'results').mkdir(parents=True, exist_ok=True)
created = []
identical = []
conflicts = []
for raw_source in sys.argv[2:]:
    source = Path(raw_source)
    for src in sorted((source / 'results').glob('*.json')):
        dst = target / 'results' / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
            created.append(src.name)
        elif src.read_bytes() == dst.read_bytes():
            identical.append(src.name)
        else:
            conflicts.append({'file': src.name, 'source': str(source), 'target': str(dst)})
statuses = {'completed': 0, 'failed': 0, 'other': 0}
failed_ordinals = []
for path in sorted((target / 'results').glob('*.json')):
    data = json.loads(path.read_text(encoding='utf-8'))
    status = data.get('status')
    if status in statuses:
        statuses[status] += 1
    else:
        statuses['other'] += 1
    if status != 'completed':
        failed_ordinals.append(int(data.get('ordinal', path.stem)))
print(json.dumps({
    'created': len(created),
    'identical': len(identical),
    'conflicts': conflicts,
    'total_results': sum(statuses.values()),
    'statuses': statuses,
    'failed_ordinals': failed_ordinals,
}, indent=2))
