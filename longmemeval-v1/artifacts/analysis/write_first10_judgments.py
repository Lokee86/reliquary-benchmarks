import json
from pathlib import Path

root = Path('.go-test-tmp/longmemeval-agent-qwen3.5-9b-first10-tailfix')
judgments = [
    ('e47becba', 'correct', 'The candidate gives Business Administration exactly.'),
    ('118b2229', 'correct', 'The candidate gives 45 minutes each way exactly.'),
    ('51a45a95', 'correct', 'The candidate identifies Target exactly.'),
    ('58bf7951', 'correct', 'The candidate identifies The Glass Menagerie exactly.'),
    ('1e043500', 'correct', 'The candidate identifies Summer Vibes exactly.'),
    ('c5e8278d', 'correct', 'The candidate identifies Johnson exactly.'),
    ('6ade9755', 'correct', 'The candidate identifies Serenity Yoga exactly.'),
    ('6f9b354f', 'incorrect', 'The expected answer is a lighter shade of gray, but the candidate says the information is unavailable.'),
    ('58ef2f1c', 'incorrect', 'The expected answer is February 14th. The candidate gives only February 2023 and omits the required day.'),
    ('f8c5f88b', 'correct', 'The candidate identifies the sports store downtown.'),
]
with (root / 'judgments.jsonl').open('w', encoding='utf-8') as handle:
    for question_id, verdict, rationale in judgments:
        handle.write(json.dumps({
            'question_id': question_id,
            'verdict': verdict,
            'judge_model': 'GPT-5.6 Thinking',
            'judge_date': '2026-08-02',
            'rationale': rationale,
            'review_required': False,
        }) + '\n')

bundle = json.loads(Path('.go-test-tmp/first10_tailfix_grading_bundle.json').read_text(encoding='utf-8'))
correct = sum(1 for _, verdict, _ in judgments if verdict == 'correct')
summary = {
    'cases': len(bundle),
    'correct': correct,
    'incorrect': len(bundle) - correct,
    'accuracy': correct / len(bundle),
    'tool_calls': sum(item['tool_call_count'] for item in bundle),
    'mean_tool_calls': sum(item['tool_call_count'] for item in bundle) / len(bundle),
    'expected_session_returned': sum(bool(item['returned_expected_source']) for item in bundle),
    'expected_session_read': sum(bool(item['read_expected_source']) for item in bundle),
    'total_tokens': sum(item['usage'].get('total_tokens', 0) for item in bundle),
    'mean_elapsed_ms': sum(item['elapsed_ms'] for item in bundle) / len(bundle),
    'reader_model': 'qwen/qwen3.5-9b',
    'continuity_revision': 'ca25b00856ce1ec029378a5db1f52d8961f421ff',
    'embedding_model': 'qwen/qwen3-embedding-8b',
    'note': 'Three reasoning-only empty reader completions required one documented mechanical retry; failed traces are preserved under attempts/.',
}
(root / 'pilot-summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
print(json.dumps(summary, indent=2))
