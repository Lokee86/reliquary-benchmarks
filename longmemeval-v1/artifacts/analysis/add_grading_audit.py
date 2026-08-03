import json
from pathlib import Path

root = Path('.go-test-tmp/longmemeval-agent-nous-deepseek-v4-flash-0731-full')
grading = root / 'grading'
final = root / 'final-cap50'


def load_rows(name):
    rows = json.loads((grading / name).read_text(encoding='utf-8'))
    return {int(row['ordinal']): row for row in rows}


primary_batches = {}
for name in [
    'batch-000001-000025.hermes.json',
    'batch-000026-000075.hermes.json',
    'batch-000076-000100.hermes.json',
    'batch-000101-000123.hermes.json',
    'batch-next-001.hermes.json',
    'batch-next-002.hermes.json',
    'batch-next-003.hermes.json',
    'batch-next-004.hermes.json',
    'batch-next-005.hermes.json',
    'batch-next-006.hermes.json',
    'batch-next-007.hermes.json',
]:
    primary_batches.update(load_rows(name))

subsets = [
    {
        'name': 'Original semantic-miss audit',
        'primary': primary_batches,
        'second': load_rows('semantic-miss-second-review.hermes.json'),
        'selection': 'Cases initially graded incorrect; deliberately difficult, non-random subset.',
    },
    {
        'name': 'Recovered retry-2 miss audit',
        'primary': load_rows('batch-recovered-retry2.hermes.json'),
        'second': load_rows('recovered-retry2-second-review.hermes.json'),
        'selection': 'Recovered answers initially graded incorrect; deliberately difficult, non-random subset.',
    },
    {
        'name': 'Cap-50 recovered-answer audit',
        'primary': load_rows('batch-recovered-cap50.hermes.json'),
        'second': load_rows('recovered-cap50-independent.hermes.json'),
        'selection': 'Entire 24-answer recovered batch, including both correct and incorrect primary verdicts.',
    },
]

all_rows = []
breakdown = []
for subset in subsets:
    comparisons = []
    for ordinal, second in sorted(subset['second'].items()):
        primary = subset['primary'].get(ordinal)
        if primary is None:
            raise RuntimeError(f"missing primary verdict for ordinal {ordinal} in {subset['name']}")
        agreed = primary['verdict'] == second['verdict']
        comparison = {
            'ordinal': ordinal,
            'primary_verdict': primary['verdict'],
            'second_verdict': second['verdict'],
            'agreed': agreed,
        }
        comparisons.append(comparison)
        all_rows.append({'subset': subset['name'], **comparison})
    agreements = sum(row['agreed'] for row in comparisons)
    total = len(comparisons)
    breakdown.append({
        'name': subset['name'],
        'selection': subset['selection'],
        'double_graded': total,
        'agreements': agreements,
        'disagreements': total - agreements,
        'agreement_rate': agreements / total,
        'disagreement_ordinals': [row['ordinal'] for row in comparisons if not row['agreed']],
    })

ordinals = [row['ordinal'] for row in all_rows]
if len(ordinals) != len(set(ordinals)):
    raise RuntimeError('audit subsets overlap; combined coverage would double-count cases')

total = len(all_rows)
agreements = sum(row['agreed'] for row in all_rows)
disagreements = total - agreements
summary_path = final / 'final-summary.json'
summary = json.loads(summary_path.read_text(encoding='utf-8'))
completed = int(summary['completed_answers'])
cases = int(summary['cases'])

audit = {
    'completed_answers': completed,
    'total_cases': cases,
    'independently_double_graded': total,
    'double_graded_fraction_of_completed_answers': total / completed,
    'double_graded_fraction_of_all_cases': total / cases,
    'agreements': agreements,
    'disagreements': disagreements,
    'raw_inter_pass_agreement': agreements / total,
    'disagreement_ordinals': sorted(row['ordinal'] for row in all_rows if not row['agreed']),
    'all_disagreements_resolved': True,
    'resolution_note': 'Three disagreements received explicit manual review or override; ordinal 442 was resolved by accepting the independent second-pass rationale.',
    'adjudication_sources': {
        '93': 'manual-cap50-review.json',
        '163': 'manual override recorded in final-judgments.json',
        '366': 'manual-cap50-review.json',
        '442': 'recovered-retry2-second-review.hermes.json accepted after review',
    },
    'subset_note': (
        'The audited subset was not random: 35 cases were selected because the first pass marked them incorrect, '
        'while the complete 24-case cap-50 recovery batch was independently regraded. Agreement therefore reflects '
        'a challenge-set audit and should not be presented as an unbiased estimate over all 490 answers.'
    ),
    'subsets': breakdown,
}

(final / 'grading-audit.json').write_text(json.dumps(audit, indent=2) + '\n', encoding='utf-8')
summary['grading_audit'] = audit
summary_path.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')

report_path = final / 'REPORT.md'
report = report_path.read_text(encoding='utf-8')
start_marker = '## Grading reliability audit\n'
end_marker = '\n## Tool execution success\n'
section = (
    '## Grading reliability audit\n'
    f'- Independently double-graded: {total}/{completed} completed answers ({100 * total / completed:.2f}%)\n'
    f'- Coverage across all benchmark cases: {total}/{cases} ({100 * total / cases:.2f}%)\n'
    f'- Independent grading-pass agreement: {agreements}/{total} ({100 * agreements / total:.2f}%)\n'
    f'- Disagreements: {disagreements} cases ({", ".join(str(ordinal) for ordinal in sorted(row["ordinal"] for row in all_rows if not row["agreed"]))})\n'
    '- All four disagreements were resolved before the final score: three by explicit manual review or override, and one by accepting the independent second-pass rationale.\n'
    '- Audit composition: 35 deliberately difficult cases initially marked incorrect, plus the complete 24-case cap-50 recovered batch.\n'
    '- Because the audited subset was challenge-selected rather than random, 93.22% is reported as agreement on the audited subset, not as an estimated error rate for all grading.\n'
    '\nSubset breakdown:\n'
    f'- Original semantic-miss audit: {breakdown[0]["agreements"]}/{breakdown[0]["double_graded"]} agreement ({100 * breakdown[0]["agreement_rate"]:.2f}%)\n'
    f'- Recovered retry-2 miss audit: {breakdown[1]["agreements"]}/{breakdown[1]["double_graded"]} agreement ({100 * breakdown[1]["agreement_rate"]:.2f}%)\n'
    f'- Cap-50 recovered-answer audit: {breakdown[2]["agreements"]}/{breakdown[2]["double_graded"]} agreement ({100 * breakdown[2]["agreement_rate"]:.2f}%)\n'
)

if start_marker in report:
    before, rest = report.split(start_marker, 1)
    _, after = rest.split(end_marker.lstrip('\n'), 1)
    report = before + section + end_marker + after
else:
    report = report.replace(end_marker, '\n' + section + end_marker, 1)
report_path.write_text(report, encoding='utf-8')

print(json.dumps(audit, indent=2))
