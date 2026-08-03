import json
import shutil
import sys
from pathlib import Path

if len(sys.argv) < 4:
    raise SystemExit('usage: build_effective_results.py <target> <prepared_root> <run_root>...')
target = Path(sys.argv[1])
prepared = Path(sys.argv[2])
runs = [Path(arg) for arg in sys.argv[3:]]
manifest = json.loads((prepared / 'private' / 'manifest.json').read_text(encoding='utf-8'))
if target.exists():
    shutil.rmtree(target)
(target / 'results').mkdir(parents=True)
selections = []
for case in manifest['cases']:
    ordinal = int(case['ordinal'])
    key = f'{ordinal:06d}'
    attempts = []
    for run in runs:
        path = run / 'results' / f'{key}.json'
        if path.exists():
            data = json.loads(path.read_text(encoding='utf-8'))
            attempts.append({'run_root': str(run), 'path': str(path), 'status': data.get('status'), 'error': data.get('error', '')})
    completed = [attempt for attempt in attempts if attempt['status'] == 'completed']
    selected = completed[0] if completed else (attempts[-1] if attempts else None)
    if selected:
        shutil.copy2(selected['path'], target / 'results' / f'{key}.json')
    selections.append({'ordinal': ordinal, 'selected': selected, 'attempts': attempts})
summary = {
    'cases': len(selections),
    'selected_results': sum(item['selected'] is not None for item in selections),
    'selected_completed': sum(item['selected'] is not None and item['selected']['status'] == 'completed' for item in selections),
    'selected_failed': sum(item['selected'] is not None and item['selected']['status'] != 'completed' for item in selections),
    'missing': [item['ordinal'] for item in selections if item['selected'] is None],
    'selections': selections,
}
(target / 'selection.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps({key: value for key, value in summary.items() if key != 'selections'}, indent=2))
