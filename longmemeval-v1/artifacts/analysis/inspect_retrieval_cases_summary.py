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
    expected = set(case.get('answer_session_ids', []))
    hits = []
    returned_expected = False
    read_expected = False
    for call in result.get('tool_calls', []):
        payload = call.get('result') or {}
        if call.get('name') in ('memory_search', 'memory_overview'):
            for rank, item in enumerate(payload.get('results', payload.get('memories', [])), start=1):
                source = source_by_conversation.get(item.get('conversation_id'))
                if source in expected:
                    returned_expected = True
                    hits.append({'call': call.get('index'), 'tool': call.get('name'), 'rank': rank, 'action': 'returned', 'fragment': item.get('fragment_handle'), 'snippet': (item.get('summary') or '')[:500]})
        elif call.get('name') == 'memory_read':
            fragment = payload.get('fragment') or {}
            source = source_by_conversation.get(fragment.get('conversation_id'))
            if source in expected:
                read_expected = True
                text = fragment.get('text') or ''
                hits.append({'call': call.get('index'), 'tool': call.get('name'), 'action': 'read', 'fragment': fragment.get('id'), 'snippet': text[:1200]})
    print(json.dumps({
        'ordinal': ordinal,
        'question': case['question'],
        'expected_answer': case['answer'],
        'candidate_answer': result.get('candidate_answer', ''),
        'tool_call_count': result.get('tool_call_count'),
        'returned_expected_source': returned_expected,
        'read_expected_source': read_expected,
        'hits': hits,
    }, ensure_ascii=False, indent=2))
