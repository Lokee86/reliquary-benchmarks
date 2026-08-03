import collections
import glob
import json
import os

root = r'.go-test-tmp/longmemeval-agent-nous-deepseek-v4-flash-0731-full/grading'
files = sorted(glob.glob(root + r'/*.hermes.json'))
by_ordinal = collections.defaultdict(list)

for filename in files:
    data = json.load(open(filename, encoding='utf-8'))
    if not isinstance(data, list):
        continue
    for row in data:
        if isinstance(row, dict) and 'ordinal' in row and 'verdict' in row:
            by_ordinal[int(row['ordinal'])].append({
                'file': os.path.basename(filename),
                'verdict': row['verdict'],
                'judge_model': row.get('judge_model', ''),
            })

duplicates = {ordinal: rows for ordinal, rows in by_ordinal.items() if len(rows) >= 2}
print(json.dumps({
    'grading_files': len(files),
    'unique_judged_cases': len(by_ordinal),
    'double_or_more_cases': len(duplicates),
    'duplicates': duplicates,
}, indent=2))
