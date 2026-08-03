import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

if len(sys.argv) != 6:
    raise SystemExit('usage: finalize_full_run.py <prepared_root> <effective_run> <grading_dir> <selection_json> <output_dir>')
prepared = Path(sys.argv[1])
effective = Path(sys.argv[2])
grading_dir = Path(sys.argv[3])
selection_path = Path(sys.argv[4])
output = Path(sys.argv[5])
output.mkdir(parents=True, exist_ok=True)


def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def safe_rate(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def new_tool_metrics():
    return {
        'calls_by_name': Counter(),
        'valid_by_name': Counter(),
        'nonempty_by_name': Counter(),
        'error_by_name': Counter(),
        'expected_hit_by_name': Counter(),
        'items_by_name': Counter(),
        'latencies_by_name': defaultdict(list),
        'error_messages': Counter(),
        'total_calls': 0,
        'valid_calls': 0,
        'nonempty_calls': 0,
        'error_calls': 0,
        'expected_hit_calls': 0,
        'payload_chars': 0,
    }


def inspect_call(call, expected_set, source_by_conversation):
    name = call.get('name') or '<missing>'
    payload = call.get('result')
    call_error = call.get('error')
    payload_error = payload.get('error') if isinstance(payload, dict) else None
    error = call_error or payload_error
    valid = False
    nonempty = False
    item_count = 0
    expected_hit = False
    returned_expected_sources = set()
    read_expected_sources = set()

    if not error and isinstance(payload, dict):
        if name == 'memory_search':
            items = payload.get('results')
            if isinstance(items, list):
                valid = True
                item_count = len(items)
                nonempty = item_count > 0
                for item in items:
                    source = source_by_conversation.get(item.get('conversation_id'))
                    if source in expected_set:
                        returned_expected_sources.add(source)
                expected_hit = bool(returned_expected_sources)
        elif name == 'memory_overview':
            items = payload.get('memories')
            if isinstance(items, list):
                valid = True
                item_count = len(items)
                nonempty = item_count > 0
                for item in items:
                    source = source_by_conversation.get(item.get('conversation_id'))
                    if source in expected_set:
                        returned_expected_sources.add(source)
                expected_hit = bool(returned_expected_sources)
        elif name == 'memory_read':
            fragment = payload.get('fragment')
            if isinstance(fragment, dict):
                valid = True
                item_count = 1
                nonempty = bool(fragment.get('text') or payload.get('turns'))
                source = source_by_conversation.get(fragment.get('conversation_id'))
                if source in expected_set:
                    read_expected_sources.add(source)
                expected_hit = bool(read_expected_sources)
        else:
            valid = True
            nonempty = bool(payload)
            item_count = int(nonempty)

    return {
        'name': name,
        'valid': valid,
        'nonempty': nonempty,
        'item_count': item_count,
        'expected_hit': expected_hit,
        'returned_expected_sources': returned_expected_sources,
        'read_expected_sources': read_expected_sources,
        'error': error,
        'elapsed_ms': float(call.get('elapsed_ms', 0) or 0),
        'payload_chars': len(json.dumps(payload, ensure_ascii=False, separators=(',', ':'))) if payload is not None else 0,
    }


def record_call(metrics, inspected):
    name = inspected['name']
    metrics['total_calls'] += 1
    metrics['calls_by_name'][name] += 1
    metrics['payload_chars'] += inspected['payload_chars']
    metrics['items_by_name'][name] += inspected['item_count']
    metrics['latencies_by_name'][name].append(inspected['elapsed_ms'])
    if inspected['valid']:
        metrics['valid_calls'] += 1
        metrics['valid_by_name'][name] += 1
    if inspected['nonempty']:
        metrics['nonempty_calls'] += 1
        metrics['nonempty_by_name'][name] += 1
    if inspected['expected_hit']:
        metrics['expected_hit_calls'] += 1
        metrics['expected_hit_by_name'][name] += 1
    if inspected['error']:
        metrics['error_calls'] += 1
        metrics['error_by_name'][name] += 1
        metrics['error_messages'][str(inspected['error'])] += 1


def serialize_tool_metrics(metrics, case_or_attempt_count, with_tool_calls):
    names = sorted(metrics['calls_by_name'])
    per_tool = {}
    for name in names:
        calls = metrics['calls_by_name'][name]
        latencies = metrics['latencies_by_name'][name]
        per_tool[name] = {
            'calls': calls,
            'valid_executions': metrics['valid_by_name'][name],
            'invocation_success_rate': safe_rate(metrics['valid_by_name'][name], calls),
            'execution_errors': metrics['error_by_name'][name],
            'execution_error_rate': safe_rate(metrics['error_by_name'][name], calls),
            'nonempty_results': metrics['nonempty_by_name'][name],
            'nonempty_result_rate': safe_rate(metrics['nonempty_by_name'][name], calls),
            'expected_source_hit_calls': metrics['expected_hit_by_name'][name],
            'expected_source_hit_rate_per_call': safe_rate(metrics['expected_hit_by_name'][name], calls),
            'returned_items': metrics['items_by_name'][name],
            'mean_items_per_call': safe_rate(metrics['items_by_name'][name], calls),
            'mean_latency_ms': statistics.mean(latencies) if latencies else 0.0,
            'median_latency_ms': statistics.median(latencies) if latencies else 0.0,
            'max_latency_ms': max(latencies) if latencies else 0.0,
        }
    return {
        'scope_count': case_or_attempt_count,
        'scopes_with_tool_calls': with_tool_calls,
        'tool_called_rate': safe_rate(with_tool_calls, case_or_attempt_count),
        'total_calls': metrics['total_calls'],
        'valid_executions': metrics['valid_calls'],
        'invocation_success_rate': safe_rate(metrics['valid_calls'], metrics['total_calls']),
        'execution_errors': metrics['error_calls'],
        'execution_error_rate': safe_rate(metrics['error_calls'], metrics['total_calls']),
        'nonempty_results': metrics['nonempty_calls'],
        'nonempty_result_rate': safe_rate(metrics['nonempty_calls'], metrics['total_calls']),
        'expected_source_hit_calls': metrics['expected_hit_calls'],
        'expected_source_hit_rate_per_call': safe_rate(metrics['expected_hit_calls'], metrics['total_calls']),
        'mean_calls_per_scope': safe_rate(metrics['total_calls'], case_or_attempt_count),
        'approx_payload_tokens': round(metrics['payload_chars'] / 4),
        'payload_token_note': 'Approximation from serialized tool-result characters divided by four; exact tool-result token counts were not logged.',
        'per_tool': per_tool,
        'error_messages': dict(metrics['error_messages']),
    }


# Load semantic judgments. Preliminary files first; retry/review/final files override them.
judgment_files = []
for path in grading_dir.glob('*.json'):
    if path.name.endswith('.summary.json') or path.name.startswith('input-') or path.name.endswith('-input.json'):
        continue
    try:
        payload = load_json(path)
    except Exception:
        continue
    if isinstance(payload, list) and payload and isinstance(payload[0], dict) and 'verdict' in payload[0]:
        priority = 0
        lowered = path.name.lower()
        if 'retry' in lowered:
            priority += 10
        if 'second-review' in lowered or 'independent' in lowered:
            priority += 20
        if 'final' in lowered or 'manual' in lowered:
            priority += 30
        judgment_files.append((priority, path.name, path, payload))
judgment_files.sort(key=lambda item: (item[0], item[1]))
judgments = {}
judgment_sources = {}
for _, _, path, payload in judgment_files:
    for item in payload:
        ordinal = int(item['ordinal'])
        judgments[ordinal] = item
        judgment_sources[ordinal] = path.name

# Manual adjudications already established during review.
manual_judgments = {
    13: {
        'question_id': 'c960da58',
        'verdict': 'correct',
        'rationale': 'The candidate clearly states the last confirmed count is 20; the hypothetical 21-playlist scenario does not replace the confirmed answer.',
    },
    163: {
        'question_id': 'd3ab962e',
        'verdict': 'correct',
        'rationale': 'The candidate explicitly adds the 5-mile and 3-mile hikes and gives the expected total of 8 miles.',
    },
}
for ordinal, item in manual_judgments.items():
    judgments[ordinal] = {
        'ordinal': ordinal,
        'question_id': item['question_id'],
        'verdict': item['verdict'],
        'rationale': item['rationale'],
        'review_required': False,
        'judge_model': 'GPT-5.6 Thinking manual review',
    }
    judgment_sources[ordinal] = 'manual-override'

selection = load_json(selection_path) if selection_path.exists() else {'selections': []}
selection_by_ordinal = {int(item['ordinal']): item for item in selection.get('selections', [])}

records = []
missing_judgments = []
retrieval_all = Counter()
retrieval_completed = Counter()
error_counts = Counter()
effective_tool_metrics = new_tool_metrics()
all_attempt_tool_metrics = new_tool_metrics()
effective_cases_with_tools = 0
all_attempts = 0
all_attempts_with_tools = 0
tool_call_counts = []
unique_query_counts = []
reformulation_counts = []
first_expected_ranks = []
first_expected_call_indices = []
expected_session_count = 0
returned_expected_session_count = 0
read_expected_session_count = 0
total_tokens = 0
prompt_tokens = 0
completion_tokens = 0
elapsed_values = []
semantic_misses = []
mechanical_failures = []
recovered_cases = []

for ordinal in range(1, 501):
    key = f'{ordinal:06d}'
    case = load_json(prepared / 'private' / key / 'case.json')
    provenance = load_json(prepared / 'private' / key / 'provenance.json')
    result_path = effective / 'results' / f'{key}.json'
    result = load_json(result_path) if result_path.exists() else {'status': 'missing', 'error': 'missing effective result', 'tool_calls': []}
    status = result.get('status', '')
    expected_sources = list(case.get('answer_session_ids', []))
    expected_set = set(expected_sources)
    source_by_conversation = {item['conversation_id']: item['source_session_id'] for item in provenance}
    returned_sources = set()
    read_sources = set()
    first_rank = None
    first_call_index = None
    query_values = []
    calls_list = result.get('tool_calls', [])
    all_calls_valid = bool(calls_list)
    if calls_list:
        effective_cases_with_tools += 1
    for call in calls_list:
        inspected = inspect_call(call, expected_set, source_by_conversation)
        record_call(effective_tool_metrics, inspected)
        all_calls_valid = all_calls_valid and inspected['valid']
        returned_sources.update(inspected['returned_expected_sources'])
        read_sources.update(inspected['read_expected_sources'])
        if call.get('name') in ('memory_search', 'memory_overview'):
            arguments = call.get('arguments')
            query = arguments.get('query') if isinstance(arguments, dict) else None
            if isinstance(query, str) and query.strip():
                query_values.append(query.strip())
            payload = call.get('result') or {}
            items = payload.get('results', payload.get('memories', [])) if isinstance(payload, dict) else []
            if isinstance(items, list):
                for rank, item in enumerate(items, start=1):
                    source = source_by_conversation.get(item.get('conversation_id'))
                    if source in expected_set:
                        if first_call_index is None:
                            first_call_index = int(call.get('index', 0) or 0)
                            first_rank = rank
                        break

    unique_queries = len(dict.fromkeys(query_values))
    reformulations = max(unique_queries - 1, 0)
    unique_query_counts.append(unique_queries)
    reformulation_counts.append(reformulations)
    if first_rank is not None:
        first_expected_ranks.append(first_rank)
    if first_call_index is not None:
        first_expected_call_indices.append(first_call_index)

    any_returned = bool(expected_set & returned_sources) if expected_set else True
    all_returned = expected_set.issubset(returned_sources)
    any_read = bool(expected_set & read_sources) if expected_set else True
    all_read = expected_set.issubset(read_sources)
    expected_session_count += len(expected_set)
    returned_expected_session_count += len(expected_set & returned_sources)
    read_expected_session_count += len(expected_set & read_sources)

    retrieval_all['cases'] += 1
    retrieval_all['any_expected_returned'] += int(any_returned)
    retrieval_all['all_expected_returned'] += int(all_returned)
    retrieval_all['any_expected_read'] += int(any_read)
    retrieval_all['all_expected_read'] += int(all_read)
    retrieval_all['all_calls_valid'] += int(all_calls_valid)
    if status == 'completed':
        retrieval_completed['cases'] += 1
        retrieval_completed['any_expected_returned'] += int(any_returned)
        retrieval_completed['all_expected_returned'] += int(all_returned)
        retrieval_completed['any_expected_read'] += int(any_read)
        retrieval_completed['all_expected_read'] += int(all_read)
        retrieval_completed['all_calls_valid'] += int(all_calls_valid)

    calls = int(result.get('tool_call_count', len(calls_list)) or 0)
    usage = result.get('usage') or {}
    tool_call_counts.append(calls)
    prompt_tokens += int(usage.get('prompt_tokens', 0) or 0)
    completion_tokens += int(usage.get('completion_tokens', 0) or 0)
    total_tokens += int(usage.get('total_tokens', 0) or 0)
    if result.get('elapsed_ms') is not None:
        elapsed_values.append(float(result['elapsed_ms']))

    selected_info = selection_by_ordinal.get(ordinal, {})
    selected = selected_info.get('selected')
    attempts = selected_info.get('attempts', [])
    attempt_count = len(attempts)
    recovered = bool(selected and selected.get('status') == 'completed' and 'full' not in selected.get('run_root', ''))
    if recovered:
        recovered_cases.append(ordinal)

    # Aggregate raw tool success across every logged attempt, not only the selected effective attempt.
    for attempt in attempts:
        attempt_path = Path(attempt.get('path', ''))
        if not attempt_path.exists():
            continue
        all_attempts += 1
        attempt_result = load_json(attempt_path)
        attempt_calls = attempt_result.get('tool_calls', [])
        if attempt_calls:
            all_attempts_with_tools += 1
        for call in attempt_calls:
            record_call(all_attempt_tool_metrics, inspect_call(call, expected_set, source_by_conversation))

    if status != 'completed':
        verdict = 'mechanical_failure'
        correct = False
        classification = 'mechanical_failure'
        rationale = result.get('error', '') or 'No completed answer.'
        error_counts[rationale] += 1
        mechanical_failures.append({
            'ordinal': ordinal,
            'question_id': case['question_id'],
            'question': case['question'],
            'error': rationale,
            'attempt_count': attempt_count,
            'any_expected_returned': any_returned,
            'all_expected_returned': all_returned,
            'any_expected_read': any_read,
            'all_expected_read': all_read,
        })
    else:
        judge = judgments.get(ordinal)
        if judge is None:
            missing_judgments.append(ordinal)
            verdict = 'missing_judgment'
            correct = False
            classification = 'ungraded_completed_answer'
            rationale = 'No semantic judgment found.'
        else:
            verdict = judge.get('verdict')
            correct = verdict == 'correct'
            rationale = judge.get('rationale', '')
            if correct:
                classification = 'correct'
            elif all_read:
                classification = 'reader_reasoning_failure'
            elif all_returned:
                classification = 'reader_evidence_selection_failure'
            else:
                classification = 'retrieval_coverage_failure'
            if not correct:
                semantic_misses.append({
                    'ordinal': ordinal,
                    'question_id': case['question_id'],
                    'question_type': case['question_type'],
                    'question': case['question'],
                    'expected_answer': case['answer'],
                    'candidate_answer': result.get('candidate_answer', ''),
                    'classification': classification,
                    'any_expected_returned': any_returned,
                    'all_expected_returned': all_returned,
                    'any_expected_read': any_read,
                    'all_expected_read': all_read,
                    'tool_call_count': calls,
                    'rationale': rationale,
                    'judgment_source': judgment_sources.get(ordinal),
                })

    records.append({
        'ordinal': ordinal,
        'question_id': case['question_id'],
        'question_type': case['question_type'],
        'question': case['question'],
        'expected_answer': case['answer'],
        'candidate_answer': result.get('candidate_answer', ''),
        'status': status,
        'error': result.get('error', ''),
        'verdict': verdict,
        'correct': correct,
        'classification': classification,
        'rationale': rationale,
        'judgment_source': judgment_sources.get(ordinal),
        'tool_call_count': calls,
        'unique_retrieval_queries': unique_queries,
        'query_reformulations': reformulations,
        'all_tool_calls_valid': all_calls_valid,
        'first_expected_rank': first_rank,
        'first_expected_call_index': first_call_index,
        'expected_source_count': len(expected_sources),
        'returned_expected_source_count': len(expected_set & returned_sources),
        'read_expected_source_count': len(expected_set & read_sources),
        'any_expected_returned': any_returned,
        'all_expected_returned': all_returned,
        'any_expected_read': any_read,
        'all_expected_read': all_read,
        'attempt_count': attempt_count,
        'selected_run_root': selected.get('run_root') if selected else None,
        'recovered_by_retry': recovered,
    })

completed = sum(record['status'] == 'completed' for record in records)
correct = sum(record['correct'] for record in records)
semantic_incorrect = sum(record['status'] == 'completed' and not record['correct'] for record in records)
mechanical = len(records) - completed
classification_counts = Counter(record['classification'] for record in records)


def retrieval_summary(counter):
    cases = counter['cases']
    return {
        'cases': cases,
        'any_expected_returned': counter['any_expected_returned'],
        'all_expected_returned': counter['all_expected_returned'],
        'any_expected_read': counter['any_expected_read'],
        'all_expected_read': counter['all_expected_read'],
        'all_tool_calls_valid': counter['all_calls_valid'],
        'any_expected_returned_rate': safe_rate(counter['any_expected_returned'], cases),
        'all_expected_returned_rate': safe_rate(counter['all_expected_returned'], cases),
        'any_expected_read_rate': safe_rate(counter['any_expected_read'], cases),
        'all_expected_read_rate': safe_rate(counter['all_expected_read'], cases),
        'all_tool_calls_valid_rate': safe_rate(counter['all_calls_valid'], cases),
    }


def accuracy_bucket(predicate):
    bucket = [record for record in records if record['status'] == 'completed' and predicate(record)]
    return {
        'cases': len(bucket),
        'correct': sum(record['correct'] for record in bucket),
        'accuracy': safe_rate(sum(record['correct'] for record in bucket), len(bucket)),
    }

summary = {
    'cases': len(records),
    'completed_answers': completed,
    'mechanical_failures': mechanical,
    'semantic_correct': correct,
    'semantic_incorrect': semantic_incorrect,
    'end_to_end_accuracy': safe_rate(correct, len(records)),
    'answered_semantic_accuracy': safe_rate(correct, completed),
    'recovered_by_retry': len(recovered_cases),
    'recovered_ordinals': recovered_cases,
    'missing_judgments': missing_judgments,
    'classification_counts': dict(classification_counts),
    'tool_success_effective_attempts': serialize_tool_metrics(effective_tool_metrics, len(records), effective_cases_with_tools),
    'tool_success_all_logged_attempts': serialize_tool_metrics(all_attempt_tool_metrics, all_attempts, all_attempts_with_tools),
    'retrieval_all_cases': retrieval_summary(retrieval_all),
    'retrieval_completed_answers': retrieval_summary(retrieval_completed),
    'expected_session_coverage': {
        'required_sessions': expected_session_count,
        'returned_sessions': returned_expected_session_count,
        'read_sessions': read_expected_session_count,
        'returned_coverage_rate': safe_rate(returned_expected_session_count, expected_session_count),
        'read_coverage_rate': safe_rate(read_expected_session_count, expected_session_count),
    },
    'retrieval_navigation': {
        'mean_unique_queries_per_case': statistics.mean(unique_query_counts) if unique_query_counts else 0.0,
        'mean_reformulations_per_case': statistics.mean(reformulation_counts) if reformulation_counts else 0.0,
        'total_reformulations': sum(reformulation_counts),
        'cases_with_expected_source_returned': len(first_expected_ranks),
        'mean_first_expected_rank': statistics.mean(first_expected_ranks) if first_expected_ranks else None,
        'median_first_expected_rank': statistics.median(first_expected_ranks) if first_expected_ranks else None,
        'mean_first_expected_call_index': statistics.mean(first_expected_call_indices) if first_expected_call_indices else None,
        'median_first_expected_call_index': statistics.median(first_expected_call_indices) if first_expected_call_indices else None,
    },
    'accuracy_conditioned_on_retrieval': {
        'all_expected_read': accuracy_bucket(lambda r: r['all_expected_read']),
        'some_expected_read_not_all': accuracy_bucket(lambda r: r['any_expected_read'] and not r['all_expected_read']),
        'expected_returned_not_read': accuracy_bucket(lambda r: r['any_expected_returned'] and not r['any_expected_read']),
        'no_expected_returned': accuracy_bucket(lambda r: not r['any_expected_returned']),
    },
    'usage': {
        'total_tool_calls': sum(tool_call_counts),
        'mean_tool_calls': statistics.mean(tool_call_counts) if tool_call_counts else 0.0,
        'median_tool_calls': statistics.median(tool_call_counts) if tool_call_counts else 0.0,
        'max_tool_calls': max(tool_call_counts) if tool_call_counts else 0,
        'prompt_tokens': prompt_tokens,
        'completion_tokens': completion_tokens,
        'total_tokens': total_tokens,
        'mean_elapsed_ms': statistics.mean(elapsed_values) if elapsed_values else 0.0,
        'median_elapsed_ms': statistics.median(elapsed_values) if elapsed_values else 0.0,
    },
    'mechanical_error_counts': dict(error_counts),
    'judgment_files': [item[2].name for item in judgment_files],
}

(output / 'final-summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
(output / 'final-judgments.json').write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding='utf-8')
(output / 'semantic-misses.json').write_text(json.dumps(semantic_misses, indent=2, ensure_ascii=False), encoding='utf-8')
(output / 'mechanical-failures.json').write_text(json.dumps(mechanical_failures, indent=2, ensure_ascii=False), encoding='utf-8')
(output / 'tool-success.json').write_text(json.dumps({
    'effective_attempts': summary['tool_success_effective_attempts'],
    'all_logged_attempts': summary['tool_success_all_logged_attempts'],
    'retrieval_all_cases': summary['retrieval_all_cases'],
    'retrieval_completed_answers': summary['retrieval_completed_answers'],
    'expected_session_coverage': summary['expected_session_coverage'],
    'retrieval_navigation': summary['retrieval_navigation'],
    'accuracy_conditioned_on_retrieval': summary['accuracy_conditioned_on_retrieval'],
}, indent=2, ensure_ascii=False), encoding='utf-8')

lines = [
    '# LongMemEval Full Run',
    '',
    f'- Cases: {len(records)}',
    f'- Completed answers: {completed}',
    f'- Mechanical failures: {mechanical}',
    f'- Semantic correct: {correct}',
    f'- Semantic incorrect: {semantic_incorrect}',
    f'- End-to-end accuracy: {summary["end_to_end_accuracy"]:.2%}',
    f'- Answered semantic accuracy: {summary["answered_semantic_accuracy"]:.2%}',
    f'- Recovered by retry: {len(recovered_cases)}',
    '',
    '## Tool execution success',
    f'- Effective selected attempts: {summary["tool_success_effective_attempts"]["invocation_success_rate"]:.2%} ({summary["tool_success_effective_attempts"]["valid_executions"]}/{summary["tool_success_effective_attempts"]["total_calls"]})',
    f'- All logged attempts: {summary["tool_success_all_logged_attempts"]["invocation_success_rate"]:.2%} ({summary["tool_success_all_logged_attempts"]["valid_executions"]}/{summary["tool_success_all_logged_attempts"]["total_calls"]})',
]
for name, values in summary['tool_success_effective_attempts']['per_tool'].items():
    lines.append(f'- {name}: {values["invocation_success_rate"]:.2%} execution, {values["nonempty_result_rate"]:.2%} nonempty, {values["expected_source_hit_rate_per_call"]:.2%} expected-source hit/call')
lines.extend([
    '',
    '## Retrieval success',
    f'- Any expected source returned, all cases: {summary["retrieval_all_cases"]["any_expected_returned_rate"]:.2%}',
    f'- All expected sources returned, all cases: {summary["retrieval_all_cases"]["all_expected_returned_rate"]:.2%}',
    f'- Any expected source read, all cases: {summary["retrieval_all_cases"]["any_expected_read_rate"]:.2%}',
    f'- All expected sources read, all cases: {summary["retrieval_all_cases"]["all_expected_read_rate"]:.2%}',
    f'- Expected session return coverage: {summary["expected_session_coverage"]["returned_coverage_rate"]:.2%}',
    f'- Expected session read coverage: {summary["expected_session_coverage"]["read_coverage_rate"]:.2%}',
    '',
    '## Failure classification',
])
for name, count in sorted(classification_counts.items()):
    lines.append(f'- {name}: {count}')
lines.extend(['', '## Semantic misses'])
for miss in semantic_misses:
    lines.append(f'- {miss["ordinal"]}: {miss["classification"]} — {miss["question"]}')
lines.extend(['', '## Mechanical failures'])
for failure in mechanical_failures:
    lines.append(f'- {failure["ordinal"]}: {failure["error"]}')
(output / 'REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print(json.dumps(summary, indent=2, ensure_ascii=False))
