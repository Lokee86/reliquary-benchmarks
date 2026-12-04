import json

from memory_query_contract import assessment_tool, validate_assessment


MAX_ASSESSMENT_ATTEMPTS = 3


MEMORY_QUERY = {
    "type": "function",
    "function": {
        "name": "memory_query",
        "description": (
            "Resolve one concrete question about prior historical state. A separate Query Agent "
            "assesses bounded evidence while deterministic software owns retrieval progression."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "evidence_mode": {
                    "type": "string",
                    "enum": ["summary", "exact"],
                },
            },
            "required": ["question", "evidence_mode"],
            "additionalProperties": False,
        },
    },
}

ASSESS_EVIDENCE = {
    "type": "function",
    "function": {
        "name": "assess_evidence",
        "description": "Assess the supplied evidence candidates against the one memory query.",
        "parameters": {
            "type": "object",
            "properties": {
                "decisions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "candidate_id": {"type": "string"},
                            "verdict": {
                                "type": "string",
                                "enum": ["no", "sufficient", "needs_source"],
                            },
                        },
                        "required": ["candidate_id", "verdict"],
                        "additionalProperties": False,
                    },
                },
                "answer": {
                    "type": "string",
                    "description": (
                        "If any candidate is sufficient, answer the query using only sufficient "
                        "evidence. Otherwise return an empty string."
                    ),
                },
            },
            "required": ["decisions", "answer"],
            "additionalProperties": False,
        },
    },
}

QUERY_SYSTEM_PROMPT = """
You are a Query Agent resolving exactly one historical-memory question.

You do not choose or call retrieval tools. Deterministic software performs retrieval and presents
batches of evidence candidates to you. Your job is semantic assessment only.

For every candidate return exactly one verdict:
- no: this candidate does not plausibly answer the query.
- sufficient: this candidate contains enough grounded context to answer the query now.
- needs_source: this candidate is relevant, but you need the offered deeper source layer before answering.

Rules:
- Judge each candidate independently against the original query.
- Do not accept merely topical or identity-only evidence.
- A memory can be sufficient; do not request provenance automatically.
- In exact evidence mode, request deeper source when the memory summary does not preserve the exact
  prior artifact or choices required by the query.
- If one or more candidates are sufficient, put the bounded grounded answer in `answer`.
- If none are sufficient, `answer` must be empty.
- Never invent missing historical facts.
"""


class MemoryQueryAgent:
    def __init__(self, client, candidate_limit=6):
        self.client = client
        self.candidate_limit = candidate_limit

    def run(self, question, evidence_mode, adapter, session_id, compacted=False):
        del session_id, compacted
        messages = [
            {"role": "system", "content": QUERY_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Evidence mode: {evidence_mode}\n\nQuery: {question}",
            },
        ]
        trace = []
        assessment_calls = 0
        retrieval_calls = 0

        memory = adapter.memory_search(question, limit=self.candidate_limit, depth=3)
        retrieval_calls += 1
        memory_candidates = _memory_candidates(memory)
        assessment, assessment_calls = self._assess(
            messages, "memory", memory_candidates, assessment_calls, trace
        )
        answer = _sufficient_answer(assessment)
        if answer:
            return _result(question, evidence_mode, answer, retrieval_calls, assessment_calls, trace)

        provenance_candidates = []
        for candidate in _selected(memory_candidates, assessment, "needs_source"):
            if candidate["scope"] != "project":
                continue
            provenance = adapter.memory_provenance(candidate["memoryId"])
            retrieval_calls += 1
            provenance_candidates.append(
                {
                    "candidate_id": f"provenance:{candidate['candidate_id']}",
                    "kind": "provenance",
                    "source_candidate_id": candidate["candidate_id"],
                    "evidence": provenance,
                }
            )
        if provenance_candidates:
            assessment, assessment_calls = self._assess(
                messages, "provenance", provenance_candidates, assessment_calls, trace
            )
            answer = _sufficient_answer(assessment)
            if answer:
                return _result(question, evidence_mode, answer, retrieval_calls, assessment_calls, trace)
            echo_candidates, echo_reads = _echo_from_provenance(
                provenance_candidates, assessment, adapter
            )
            retrieval_calls += echo_reads
            if echo_candidates:
                assessment, assessment_calls = self._assess(
                    messages, "echo_from_provenance", echo_candidates, assessment_calls, trace
                )
                answer = _sufficient_answer(assessment)
                if answer:
                    return _result(
                        question, evidence_mode, answer, retrieval_calls, assessment_calls, trace
                    )

        archive = adapter.archive_search(question, self.candidate_limit)
        retrieval_calls += 1
        archive_candidates = _archive_candidates(archive)
        assessment, assessment_calls = self._assess(
            messages, "archive", archive_candidates, assessment_calls, trace
        )
        answer = _sufficient_answer(assessment)
        if answer:
            return _result(question, evidence_mode, answer, retrieval_calls, assessment_calls, trace)

        echo_candidates, echo_reads = _echo_from_archive(
            archive_candidates, assessment, adapter
        )
        retrieval_calls += echo_reads
        if echo_candidates:
            assessment, assessment_calls = self._assess(
                messages, "echo_from_archive", echo_candidates, assessment_calls, trace
            )
            answer = _sufficient_answer(assessment)
            if answer:
                return _result(question, evidence_mode, answer, retrieval_calls, assessment_calls, trace)

        return _result(
            question,
            evidence_mode,
            "",
            retrieval_calls,
            assessment_calls,
            trace,
            resolved=False,
        )

    def _assess(self, messages, stage, candidates, assessment_calls, trace):
        if not candidates:
            empty = {"decisions": [], "answer": ""}
            trace.append({"stage": stage, "candidate_count": 0, "assessment": empty})
            return empty, assessment_calls
        payload = {
            "stage": stage,
            "candidates": [_public_candidate(item) for item in candidates],
        }
        messages.append(
            {
                "role": "user",
                "content": "Assess this evidence batch:\n" + _json(payload),
            }
        )
        candidate_ids = [candidate["candidate_id"] for candidate in candidates]
        tool = assessment_tool(ASSESS_EVIDENCE, candidate_ids)
        for attempt in range(1, MAX_ASSESSMENT_ATTEMPTS + 1):
            response = self.client.chat_with_tools(messages, [tool])
            assessment_calls += 1
            if len(response.tool_calls) != 1 or response.tool_calls[0].name != "assess_evidence":
                raise RuntimeError("Query Agent must return exactly one assess_evidence tool call")

            call = response.tool_calls[0]
            assessment = dict(call.arguments)
            error = validate_assessment(assessment, candidate_ids)
            messages.append(self.client.format_assistant_tool_calls([call]))
            messages.append(
                self.client.format_tool_result(
                    call.id,
                    _json({"accepted": error is None, "error": error}),
                    name="assess_evidence",
                )
            )
            trace_entry = {
                "stage": stage,
                "candidate_count": len(candidates),
                "assessment": assessment,
            }
            if error:
                trace_entry.update(
                    {"contract_valid": False, "contract_error": error, "attempt": attempt}
                )
            trace.append(trace_entry)
            if error is None:
                return assessment, assessment_calls

        raise RuntimeError(
            f"Query Agent violated assess_evidence contract {MAX_ASSESSMENT_ATTEMPTS} times: {error}"
        )


def _memory_candidates(result):
    candidates = []
    for owner in result.get("owners", []):
        for item in owner.get("items", []):
            candidates.append(
                {
                    "candidate_id": f"memory:{owner.get('ownerId')}:{item.get('memoryId')}",
                    "kind": "memory",
                    "scope": owner.get("scope"),
                    "ownerId": owner.get("ownerId"),
                    **item,
                }
            )
    return candidates


def _archive_candidates(result):
    owner_id = result.get("ownerId")
    return [
        {
            "candidate_id": f"archive:{index}",
            "kind": "archive",
            "ownerId": owner_id,
            **item,
        }
        for index, item in enumerate(result.get("items", []))
    ]


def _selected(candidates, assessment, verdict):
    wanted = {
        item.get("candidate_id")
        for item in assessment.get("decisions", [])
        if item.get("verdict") == verdict
    }
    return [item for item in candidates if item["candidate_id"] in wanted]


def _echo_from_provenance(candidates, assessment, adapter):
    refs = []
    for candidate in _selected(candidates, assessment, "needs_source"):
        refs.extend(candidate["evidence"].get("echoRefs", []))
    return _read_echo_refs(refs, adapter, "provenance")


def _echo_from_archive(candidates, assessment, adapter):
    refs = []
    for candidate in _selected(candidates, assessment, "needs_source"):
        if candidate.get("echoRef"):
            refs.append(candidate["echoRef"])
    return _read_echo_refs(refs, adapter, "archive")


def _read_echo_refs(refs, adapter, source_kind):
    seen = set()
    candidates = []
    reads = 0
    for ref in refs:
        key = (
            ref.get("ownerId"),
            ref.get("conversationId"),
            ref.get("startMessageId"),
            ref.get("endMessageId"),
        )
        if key in seen or not all(key):
            continue
        seen.add(key)
        evidence = adapter.echo_read(*key)
        reads += 1
        candidates.append(
            {
                "candidate_id": f"echo:{source_kind}:{len(candidates)}",
                "kind": "echo",
                "source": ref,
                "evidence": evidence,
            }
        )
    return candidates, reads


def _public_candidate(candidate):
    return {key: value for key, value in candidate.items() if key != "scope" or value is not None}


def _sufficient_answer(assessment):
    if not any(
        item.get("verdict") == "sufficient"
        for item in assessment.get("decisions", [])
    ):
        return ""
    return str(assessment.get("answer", "")).strip()


def _result(
    question,
    evidence_mode,
    answer,
    retrieval_calls,
    assessment_calls,
    trace,
    resolved=True,
):
    return {
        "question": question,
        "evidence_mode": evidence_mode,
        "resolved": bool(resolved and answer),
        "answer": answer if answer else "No retrieved evidence satisfied the query.",
        "retrieval_calls": retrieval_calls,
        "assessment_calls": assessment_calls,
        "retrieval_trace": trace,
        "forced_return": False,
    }


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
