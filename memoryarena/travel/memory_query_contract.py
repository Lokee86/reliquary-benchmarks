import copy


VALID_VERDICTS = {"no", "sufficient", "needs_source"}


def assessment_tool(base_tool, candidate_ids):
    """Constrain assessment candidate IDs to the current evidence batch."""
    tool = copy.deepcopy(base_tool)
    decisions = tool["function"]["parameters"]["properties"]["decisions"]
    decisions["minItems"] = len(candidate_ids)
    decisions["maxItems"] = len(candidate_ids)
    decisions["items"]["properties"]["candidate_id"]["enum"] = list(candidate_ids)
    return tool


def validate_assessment(assessment, candidate_ids):
    """Return a contract error, or None when an evidence assessment is valid."""
    if not isinstance(assessment, dict):
        return "assessment must be an object"

    decisions = assessment.get("decisions")
    answer = assessment.get("answer")
    if not isinstance(decisions, list):
        return "decisions must be an array"
    if not isinstance(answer, str):
        return "answer must be a string"

    expected = list(candidate_ids)
    seen = []
    for decision in decisions:
        if not isinstance(decision, dict):
            return "every decision must be an object"
        candidate_id = decision.get("candidate_id")
        verdict = decision.get("verdict")
        if candidate_id not in expected:
            return f"unknown candidate_id: {candidate_id!r}"
        if verdict not in VALID_VERDICTS:
            return f"invalid verdict for {candidate_id!r}: {verdict!r}"
        seen.append(candidate_id)

    if len(seen) != len(expected) or set(seen) != set(expected):
        missing = [candidate_id for candidate_id in expected if candidate_id not in seen]
        duplicates = sorted({candidate_id for candidate_id in seen if seen.count(candidate_id) > 1})
        return f"decisions must cover each candidate exactly once; missing={missing}, duplicates={duplicates}"

    has_sufficient = any(
        decision["verdict"] == "sufficient" for decision in decisions
    )
    if has_sufficient and not answer.strip():
        return "a sufficient verdict requires a non-empty answer"
    if not has_sufficient and answer.strip():
        return "answer must be empty when no candidate is sufficient"
    return None
