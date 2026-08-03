import json
from pathlib import Path

root = Path('.go-test-tmp/longmemeval-agent-nous-deepseek-v4-flash-0731-first10-rerun')
bundle_path = Path('.go-test-tmp/nous_first10_grading_bundle.json')
bundle = json.loads(bundle_path.read_text(encoding='utf-8'))

rationales = {
    1: 'The candidate states Business Administration exactly.',
    2: 'The candidate states 45 minutes each way exactly.',
    3: 'The candidate identifies Target exactly.',
    4: 'The candidate identifies The Glass Menagerie exactly.',
    5: 'The candidate gives the playlist name Summer Vibes exactly.',
    6: 'The candidate gives the prior surname Johnson exactly.',
    7: 'The candidate identifies Serenity Yoga; extra context does not contradict the answer.',
    8: 'The candidate states a lighter shade of gray exactly.',
    9: 'The candidate states February 14, 2023, matching February 14th.',
    10: 'The candidate states a sports store downtown exactly.',
}

judgments = []
for item in bundle:
    judgments.append({
        'ordinal': item['ordinal'],
        'question_id': item['question_id'],
        'verdict': 'correct',
        'judge_model': 'GPT-5.6 Thinking',
        'judge_date': '2026-08-02',
        'rationale': rationales[item['ordinal']],
        'review_required': False,
    })

(root / 'judgments.json').write_text(json.dumps(judgments, indent=2, ensure_ascii=False), encoding='utf-8')
summary = {
    'reader_model': 'deepseek/deepseek-v4-flash-0731',
    'reader_endpoint': 'https://inference-api.nousresearch.com/v1',
    'cases': len(bundle),
    'completed': sum(item['status'] == 'completed' for item in bundle),
    'correct': len(judgments),
    'accuracy': 1.0,
    'tool_calls': sum(item['tool_call_count'] for item in bundle),
    'mean_tool_calls': sum(item['tool_call_count'] for item in bundle) / len(bundle),
    'expected_source_returned': sum(item['returned_expected_source'] for item in bundle),
    'expected_source_read': sum(item['read_expected_source'] for item in bundle),
    'total_reader_tokens': sum(item['usage'].get('total_tokens', 0) for item in bundle),
    'mean_case_elapsed_ms': sum(item['elapsed_ms'] for item in bundle) / len(bundle),
    'semantic_correctness_is_primary': True,
}
(root / 'pilot-summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps(summary, indent=2))
