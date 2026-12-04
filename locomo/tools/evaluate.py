#!/usr/bin/env python3
import argparse
import json
import re
import string
from collections import Counter, defaultdict
from pathlib import Path

from nltk.stem import PorterStemmer

STEM = PorterStemmer()
PUNCTUATION = set(string.punctuation)


def normalize(text):
    text = str(text).replace(",", "").lower()
    text = "".join(ch for ch in text if ch not in PUNCTUATION)
    text = re.sub(r"\b(a|an|the|and)\b", " ", text)
    return " ".join(text.split())


def f1_score(prediction, truth):
    pred = [STEM.stem(word) for word in normalize(prediction).split()]
    gold = [STEM.stem(word) for word in normalize(truth).split()]
    if not pred or not gold:
        return float(pred == gold)
    same = sum((Counter(pred) & Counter(gold)).values())
    if not same:
        return 0.0
    precision, recall = same / len(pred), same / len(gold)
    return 2 * precision * recall / (precision + recall)


def multi_f1(prediction, truth):
    preds = [item.strip() for item in prediction.split(",")]
    truths = [item.strip() for item in truth.split(",")]
    return sum(max(f1_score(pred, gold) for pred in preds) for gold in truths) / len(truths)


def score(row):
    prediction = str(row["prediction"])
    truth = str(row["answer"])
    category = row["category"]
    if category == 3:
        truth = truth.split(";")[0].strip()
    if category in (2, 3, 4):
        return f1_score(prediction, truth)
    if category == 1:
        return multi_f1(prediction, truth)
    if category == 5:
        lowered = prediction.lower()
        return float("no information available" in lowered or "not mentioned" in lowered)
    raise ValueError(f"unknown category {category}")


def main():
    parser = argparse.ArgumentParser(description="Score LoCoMo answers and retrieval separately")
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_category = defaultdict(list)
    retrieval = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(score(row))
        retrieval[row["category"]].append(float(row["evidence_recall"]))
    result = {
        "questions": len(rows),
        "qa_score": sum(map(score, rows)) / len(rows),
        "retrieval_evidence_recall": sum(row["evidence_recall"] for row in rows) / len(rows),
        "evidence_complete_rate": sum(bool(row["evidence_complete"]) for row in rows) / len(rows),
        "category_scores": {str(key): sum(values) / len(values) for key, values in sorted(by_category.items())},
        "category_retrieval": {str(key): sum(values) / len(values) for key, values in sorted(retrieval.items())},
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
