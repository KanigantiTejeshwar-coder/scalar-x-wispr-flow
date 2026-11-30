import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.brain.nlu import extract_intent_and_entities  # noqa: E402


def run_benchmark(dataset_path: Path) -> dict:
    samples = json.loads(dataset_path.read_text(encoding="utf-8"))
    total = len(samples)
    intent_ok = 0
    amount_ok = 0
    party_ok = 0
    all_ok = 0
    failures = []

    t0 = time.perf_counter()
    for idx, row in enumerate(samples, start=1):
        res = extract_intent_and_entities(row["text"], row["language"])
        ok_i = res.type == row["expected_type"]
        ok_a = res.amount == row["expected_amount"]
        exp_party = row["expected_party"]
        ok_p = (res.party == exp_party) if exp_party is not None else (res.party is None or res.is_daily_query or res.type == "undo")

        if ok_i:
            intent_ok += 1
        if ok_a:
            amount_ok += 1
        if ok_p:
            party_ok += 1
        if ok_i and ok_a and ok_p:
            all_ok += 1
        else:
            failures.append({
                "index": idx,
                "text": row["text"],
                "expected": {
                    "type": row["expected_type"],
                    "party": exp_party,
                    "amount": row["expected_amount"],
                },
                "got": {
                    "type": res.type,
                    "party": res.party,
                    "amount": res.amount,
                },
            })
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "total": total,
        "intent_accuracy": round(intent_ok / total * 100, 2),
        "amount_accuracy": round(amount_ok / total * 100, 2),
        "party_accuracy": round(party_ok / total * 100, 2),
        "exact_match_accuracy": round(all_ok / total * 100, 2),
        "elapsed_ms": round(elapsed_ms, 2),
        "failures": failures,
    }


if __name__ == "__main__":
    report = run_benchmark(ROOT / "tests" / "dataset_100.json")
    print(f"Total sentences      : {report['total']}")
    print(f"Intent accuracy      : {report['intent_accuracy']}%")
    print(f"Amount accuracy      : {report['amount_accuracy']}%")
    print(f"Party accuracy       : {report['party_accuracy']}%")
    print(f"Exact match accuracy : {report['exact_match_accuracy']}%")
    print(f"Total latency        : {report['elapsed_ms']} ms")
    if report["failures"]:
        print("\nMismatches:")
        for f in report["failures"]:
            print(f"  #{f['index']}: {f['text']} -> got {f['got']} expected {f['expected']}")
