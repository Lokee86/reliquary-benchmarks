import json
import sys
from pathlib import Path

prepared = Path('.go-test-tmp/longmemeval-prepared/s-98d7416c')
run_root = Path('.go-test-tmp/longmemeval-agent-nous-deepseek-v4-flash-0731-full')
for raw in sys.argv[1:]:
    ordinal = int(raw)
    key = f'{ordinal:06d}'
    case = json.loads((prepared / 'private' / key / 'case.json').read_text(encoding='utf-8'))
    provenance = json.loads((prepared / 'private' / key / 'provenance.json').read_text(encoding='utf-8'))
    result = json.loads((run_root / 'results' / f'{key}.json').read_text(encoding='utf-8'))
    source_by_conversation = {item['conversation_id']: item['source_session_id'] for item in provenance}
    expected = list(case.get('answer_session_ids', []))
    returned = {source: [] for source in expected}
    read = {source: [] for source in expected}
    for call in result.get('tool_calls', []):
        payload = call.get('result') or {}
        if call.get('name') in ('memory_search', 'memory_overview'):
            for rank, item in enumerate(payload.get('results', payload.get('memories', [])), start=1):
                source = source_by_conversation.get(item.get('conversation_id'))
                if source in returned:
                    returned[source].append({'call': call.get('index'), 'rank': rank, 'fragment': item.get('fragment_handle')})
        elif call.get('name') == 'memory_read':
            fragment = payload.get('fragment') or {}
            source = source_by_conversation.get(fragment.get('conversation_id'))
            if source in read:
                read[source].append({'call': call.get('index'), 'fragment': fragment.get('id')})
    print(json.dumps({
        'ordinal': ordinal,
        'question': case['question'],
        'expected_answer': case['answer'],
        'expected_source_count': len(expected),
        'returned_source_count': sum(bool(returned[s]) for s in expected),
        'read_source_count': sum(bool(read[s]) for s in expected),
        'all_expected_returned': all(returned[s] for s in expected),
        'all_expected_read': all(read[s] for s in expected),
        'coverage': [{'source_session_id': s, 'returned': returned[s], 'read': read[s]} for s in expected],
    }, ensure_ascii=False, indent=2))
