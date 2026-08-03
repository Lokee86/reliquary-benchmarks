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
    returned = []
    read = []
    details = []
    for call in result.get('tool_calls', []):
        payload = call.get('result') or {}
        if call.get('name') in ('memory_search', 'memory_overview'):
            for item in payload.get('results', payload.get('memories', [])):
                conv = item.get('conversation_id')
                source = source_by_conversation.get(conv)
                if source:
                    returned.append(source)
                    if source in expected:
                        details.append({'call_index': call.get('index'), 'tool': call.get('name'), 'kind': 'returned_expected', 'conversation_id': conv, 'source_session_id': source, 'fragment_handle': item.get('fragment_handle'), 'summary': item.get('summary')})
        elif call.get('name') == 'memory_read':
            fragment = payload.get('fragment') or {}
            conv = fragment.get('conversation_id')
            source = source_by_conversation.get(conv)
            if source:
                read.append(source)
                if source in expected:
                    details.append({'call_index': call.get('index'), 'tool': call.get('name'), 'kind': 'read_expected', 'conversation_id': conv, 'source_session_id': source, 'fragment_handle': fragment.get('id'), 'text': fragment.get('text')})
    print(json.dumps({
        'ordinal': ordinal,
        'question': case['question'],
        'expected_answer': case['answer'],
        'candidate_answer': result.get('candidate_answer', ''),
        'status': result.get('status'),
        'tool_call_count': result.get('tool_call_count'),
        'expected_source_ids': sorted(expected),
        'returned_expected_source': any(x in expected for x in returned),
        'read_expected_source': any(x in expected for x in read),
        'expected_source_hits': details,
    }, ensure_ascii=False, indent=2))
