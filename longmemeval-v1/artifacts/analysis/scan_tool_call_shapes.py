import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

root = Path(sys.argv[1])
by_name = defaultdict(Counter)
examples = defaultdict(list)
for path in sorted((root / 'results').glob('*.json')):
    data = json.loads(path.read_text(encoding='utf-8'))
    for call in data.get('tool_calls', []):
        name = call.get('name', '<missing>')
        c = by_name[name]
        c['calls'] += 1
        if 'result' in call:
            c['has_result'] += 1
        if call.get('result') is not None:
            c['non_null_result'] += 1
        if call.get('error'):
            c['call_error'] += 1
            if len(examples[name]) < 3:
                examples[name].append({'ordinal': data.get('ordinal'), 'call': call})
        payload = call.get('result')
        if isinstance(payload, dict):
            c['dict_result'] += 1
            if payload.get('error'):
                c['payload_error'] += 1
                if len(examples[name]) < 3:
                    examples[name].append({'ordinal': data.get('ordinal'), 'call': call})
            if name == 'memory_search':
                if isinstance(payload.get('results'), list):
                    c['valid_schema'] += 1
                    c['nonempty'] += int(bool(payload['results']))
            elif name == 'memory_overview':
                if isinstance(payload.get('memories'), list):
                    c['valid_schema'] += 1
                    c['nonempty'] += int(bool(payload['memories']))
            elif name == 'memory_read':
                fragment = payload.get('fragment')
                if isinstance(fragment, dict):
                    c['valid_schema'] += 1
                    c['nonempty'] += int(bool(fragment.get('text') or payload.get('turns')))
            else:
                c['valid_schema'] += 1
        else:
            if len(examples[name]) < 3:
                examples[name].append({'ordinal': data.get('ordinal'), 'call': call})
print(json.dumps({'by_name': {k: dict(v) for k,v in by_name.items()}, 'examples': examples}, indent=2, ensure_ascii=False, default=list))
