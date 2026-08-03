import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

root = Path(sys.argv[1])
counts = Counter()
ordinals = defaultdict(list)
for path in sorted((root / 'results').glob('*.json')):
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('status') == 'completed':
        continue
    error = data.get('error') or '<empty error>'
    counts[error] += 1
    ordinals[error].append(int(data.get('ordinal', path.stem)))
print(json.dumps({'total_failed': sum(counts.values()), 'groups': [{'error': error, 'count': count, 'ordinals': ordinals[error]} for error, count in counts.most_common()]}, indent=2))
