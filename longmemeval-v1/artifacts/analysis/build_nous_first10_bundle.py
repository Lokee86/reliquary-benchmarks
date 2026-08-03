import json
from pathlib import Path

prepared = Path('.go-test-tmp/longmemeval-prepared/s-98d7416c')
results = Path('.go-test-tmp/longmemeval-agent-nous-deepseek-v4-flash-0731-first10-rerun/results')
output = []
for ordinal in range(1, 11):
    key = f'{ordinal:06d}'
    case = json.loads((prepared / 'private' / key / 'case.json').read_text(encoding='utf-8'))
    provenance = json.loads((prepared / 'private' / key / 'provenance.json').read_text(encoding='utf-8'))
    result = json.loads((results / f'{key}.json').read_text(encoding='utf-8'))
    source_by_conversation = {item['conversation_id']: item['source_session_id'] for item in provenance}
    returned_sources, read_sources = [], []
    for call in result.get('tool_calls', []):
        payload = call.get('result') or {}
        if call.get('name') in ('memory_search', 'memory_overview'):
            for item in payload.get('results', payload.get('memories', [])):
                source = source_by_conversation.get(item.get('conversation_id'))
                if source and source not in returned_sources:
                    returned_sources.append(source)
        elif call.get('name') == 'memory_read':
            source = source_by_conversation.get((payload.get('fragment') or {}).get('conversation_id'))
            if source and source not in read_sources:
                read_sources.append(source)
    expected_sources = case.get('answer_session_ids', [])
    output.append({
        'ordinal': ordinal,
        'question_id': case['question_id'],
        'question_type': case.get('question_type', ''),
        'question_date': case.get('question_date', ''),
        'question': case['question'],
        'expected_answer': case['answer'],
        'candidate_answer': result.get('candidate_answer', ''),
        'status': result.get('status', ''),
        'error': result.get('error', ''),
        'tool_call_count': result.get('tool_call_count', 0),
        'returned_expected_source': any(source in expected_sources for source in returned_sources),
        'read_expected_source': any(source in expected_sources for source in read_sources),
        'elapsed_ms': result.get('elapsed_ms'),
        'usage': result.get('usage', {}),
    })
Path('.go-test-tmp/nous_first10_grading_bundle.json').write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding='utf-8')
print('wrote', len(output))
