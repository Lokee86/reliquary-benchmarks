import os
import subprocess
from pathlib import Path

values = {}
for raw in Path('.env').read_text(encoding='utf-8-sig').splitlines():
    line = raw.strip()
    if not line or line.startswith('#') or '=' not in line:
        continue
    key, value = line.split('=', 1)
    values[key.strip()] = value.strip().strip('"').strip("'")

env = os.environ.copy()
env.update(values)
env.update({
    'CONTINUITY_MANAGED_EMBEDDING': 'false',
    'CONTINUITY_EMBEDDING_MODEL': 'qwen/qwen3-embedding-8b',
    'CONTINUITY_EMBEDDING_DIMENSIONS': '4096',
})
root = Path('.go-test-tmp/longmemeval-ingested/s-98d7416c-qwen3-embedding-8b/archives')
cases = [
    ('000002', 'session-000008', '45 minutes each way commute duration'),
    ('000009', 'session-000050', 'February 14 fundraising dinner date'),
]
for ordinal, conversation, query in cases:
    case_env = env.copy()
    case_env['CONTINUITY_STORE'] = str((root / f'{ordinal}.cva').resolve())
    result = subprocess.run([
        'go', 'run', './cmd/continuity', 'memory_search',
        '--query', query, '--limit', '10', '--conversation', conversation,
    ], env=case_env, text=True, capture_output=True, check=True)
    Path(f'.go-test-tmp/followup-search-{ordinal}.json').write_text(result.stdout, encoding='utf-8')
    print(ordinal, 'ok')
