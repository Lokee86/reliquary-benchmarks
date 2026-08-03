import json
path = r'.go-test-tmp/longmemeval-agent-nous-deepseek-v4-flash-0731-full/final-cap50/final-judgments.json'
rows = json.load(open(path, encoding='utf-8'))
for row in rows:
    if row['ordinal'] in {93, 163, 366, 442}:
        print(json.dumps({
            'ordinal': row['ordinal'],
            'verdict': row['verdict'],
            'judgment_source': row['judgment_source'],
            'rationale': row['rationale'],
        }, ensure_ascii=False))
