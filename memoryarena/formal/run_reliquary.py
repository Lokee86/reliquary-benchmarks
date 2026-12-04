import argparse
import json
import re
import sys
from pathlib import Path

from datasets import load_dataset

HERE = Path(__file__).resolve().parent
TRAVEL = HERE.parent / "travel"
DEFAULT_MEMORYARENA = Path(r"C:\!bin\benchmarks\MemoryArena")
DEFAULT_RELIQUARY_CONFIG = Path(r"C:\!bin\workspace\Reliquary\reliquary.cfg")

for path in (DEFAULT_MEMORYARENA, HERE, TRAVEL):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from formal_reasoning_agent import FormalReasoningAgent
from reliquary_adapter import ReliquaryAdapter
from required_tool_client import RequiredToolBridgeClient


JUDGE_RESULT = {
    "type": "function",
    "function": {
        "name": "judge_result",
        "description": "Return whether the proposed answer is mathematically equivalent to the reference answer.",
        "parameters": {
            "type": "object",
            "properties": {
                "correct": {"type": "boolean"},
                "reason": {"type": "string"},
            },
            "required": ["correct", "reason"],
            "additionalProperties": False,
        },
    },
}


def main():
    args = parse_args()
    if str(args.memoryarena_root) not in sys.path:
        sys.path.insert(0, str(args.memoryarena_root))

    dataset = load_dataset("ZexueHe/memoryarena", args.dataset, split="test")
    paper = dataset[args.paper_index]
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    stem = f"{args.dataset}-{args.paper_index}-{safe_name(paper['paper_name'])}"
    rel_path = output / f"{stem}.prj.rel"
    phy_path = output / f"{stem}.phy"
    results_path = output / "results.json"

    agent = FormalReasoningAgent(
        model_name=args.model,
        context_model=args.context_model,
        query_model=args.query_model,
        max_steps=args.max_steps,
    )
    judge_client = RequiredToolBridgeClient(
        model_name=args.judge_model or args.model,
        max_completion_tokens=4096,
        reasoning_effort=None,
    )
    results = []

    with ReliquaryAdapter() as memory:
        init = memory.initialize(args.reliquary_config, rel_path, phy_path)
        judge_client.bind(memory)
        for index, (question, reference, background) in enumerate(
            zip(paper["questions"], paper["answers"], paper["backgrounds"]), start=1
        ):
            session_id = f"formal-{args.dataset}-{args.paper_index}-q{index}"
            memory.open_session(session_id)
            if index == 1 and args.seed_first_reference:
                task = render_seed_task(question, background)
                memory.append_message(session_id, "user", task)
                memory.append_message(session_id, "assistant", reference)
                run = {
                    "answer": reference,
                    "context_search": empty_context_stats(),
                    "steps": [],
                }
                judgement = {"correct": True, "reason": "Seeded benchmark reference."}
            else:
                run = agent.run_problem(
                    question=question,
                    background=background,
                    label=f"{paper['paper_name']} problem {index}",
                    session_id=session_id,
                    adapter=memory,
                )
                judgement = judge_answer(
                    judge_client,
                    question,
                    run["answer"],
                    reference,
                )
            memory.finalize_explicit(session_id)
            status = memory.wait_quiescent(timeout=args.quiescence_timeout)
            memory.close_session(session_id)
            entry = {
                "index": index,
                "question": question,
                "reference": reference,
                "answer": run["answer"],
                "correct": judgement["correct"],
                "judge_reason": judgement["reason"],
                "context_search": run["context_search"],
                "steps": run["steps"],
                "background_status": status,
            }
            results.append(entry)
            print(
                f"[{index}/{len(paper['questions'])}] correct={judgement['correct']} "
                f"context_queries={run['context_search']['memory_queries']} "
                f"retrieval_calls={run['context_search']['query_retrieval_calls']}",
                flush=True,
            )

        final_status = memory.background_status()

    payload = {
        "dataset": args.dataset,
        "paper_index": args.paper_index,
        "paper_name": paper["paper_name"],
        "model": args.model,
        "context_model": args.context_model or args.model,
        "query_model": args.query_model or args.context_model or args.model,
        "judge_model": args.judge_model or args.model,
        "correct": sum(bool(item["correct"]) for item in results),
        "total": len(results),
        "progress_score": sum(bool(item["correct"]) for item in results) / len(results),
        "results": results,
        "usage": agent.usage(),
        "final_background_status": final_status,
        "init": init,
    }
    results_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("paper_name", "correct", "total", "progress_score")}, indent=2))
    print(f"results: {results_path}")


def judge_answer(client, question, proposed, reference):
    messages = [
        {
            "role": "system",
            "content": (
                "You are a strict formal-reasoning benchmark judge. Determine whether the proposed "
                "answer is mathematically equivalent to the reference answer for the given question. "
                "Ignore harmless differences in wording or algebraic form. Do not solve a different problem."
            ),
        },
        {
            "role": "user",
            "content": (
                f"QUESTION:\n{question}\n\nPROPOSED ANSWER:\n{proposed}\n\n"
                f"REFERENCE ANSWER:\n{reference}"
            ),
        },
    ]
    response = client.chat_with_tools(messages, [JUDGE_RESULT])
    call = response.tool_calls[0]
    return {
        "correct": bool(call.arguments.get("correct")),
        "reason": str(call.arguments.get("reason", "")),
    }


def render_seed_task(question, background):
    background = (background or "").strip()
    return (
        "### BACKGROUND\n"
        + (background if background else "No background is supplied for this problem.")
        + "\n\n### PROBLEM\n"
        + str(question).strip()
    )


def empty_context_stats():
    return {
        "architecture": "seeded-reference",
        "context_retrieval_rounds": 0,
        "context_agent_steps": 0,
        "memory_queries": 0,
        "query_retrieval_calls": 0,
        "query_assessment_calls": 0,
        "forced_query_returns": 0,
        "forced_context_return": False,
        "context_package": "",
        "unresolved": [],
        "queries": [],
        "rounds": [],
    }


def safe_name(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(value)).strip("-") or "paper"


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="formal_reasoning_phys")
    parser.add_argument("--paper-index", type=int, default=0)
    parser.add_argument("--model", default="z-ai/glm-5.3-flash")
    parser.add_argument("--context-model")
    parser.add_argument("--query-model")
    parser.add_argument("--judge-model")
    parser.add_argument("--max-steps", type=int, default=8)
    parser.add_argument("--quiescence-timeout", type=float, default=300.0)
    parser.add_argument("--memoryarena-root", type=Path, default=DEFAULT_MEMORYARENA)
    parser.add_argument("--reliquary-config", type=Path, default=DEFAULT_RELIQUARY_CONFIG)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--seed-first-reference",
        action="store_true",
        help="Persist problem 1 with its benchmark reference answer, then execute later problems.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
