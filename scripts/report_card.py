"""The report card: 20 searches with a known good answer.  python scripts/report_card.py

It asks our own search engine the questions in scripts/report_card.json and looks where the good
page is. Run it before and after a change, to see if the search really got better:

    python scripts/report_card.py --save before.json
    (change something)
    python scripts/report_card.py --compare before.json

To add a question, copy a block in report_card.json and change it:
    query    what somebody types
    expected in words, for people
    good     pieces of the address (regular expressions) of pages that are a right first result
    related  the same for pages that are fine in the first five (the good ones always count)
    gap      (only if needed) why our own index cannot answer this yet. It still counts as not right.
    answer   true: there must be an answer card. false: there must be none. null: both are fine
The search engine never reads that file. It is only for this test.
"""
import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUESTIONS = Path(__file__).with_suffix(".json")


def matches(patterns, url):
    return any(re.search(pattern, url) for pattern in patterns)


def ask(search, question):
    search(question["query"])  # the first time also fills SQLite's memory, so it is not measured
    times = []
    for _ in range(3):
        started = time.perf_counter()
        answer = search(question["query"])
        times.append((time.perf_counter() - started) * 1000)
    urls = [result["url"] for result in answer["results"]]
    fine = question["good"] + question.get("related", [])
    quick = answer.get("quick")
    wanted = question.get("answer")
    return {
        "query": question["query"],
        "expected": question["expected"],
        "gap": question.get("gap"),
        "first": urls[0] if urls else None,
        "correct": bool(urls) and matches(question["good"], urls[0]),
        "related_in_5": sum(matches(fine, url) for url in urls[:5]),
        "shown_in_5": len(urls[:5]),
        "card": quick["url"] if quick else None,
        # A card is right if it comes from a good page, or if there is none where none should be.
        "card_ok": wanted is None or (bool(quick) and matches(fine, quick["url"]) if wanted else quick is None),
        "ms": round(statistics.median(times), 1),
    }


def show(rows, before=None):
    old = {row["query"]: row for row in before or []}
    for number, row in enumerate(rows, start=1):
        change = ""
        if row["query"] in old and old[row["query"]]["correct"] != row["correct"]:
            change = "   (better than before)" if row["correct"] else "   (WORSE than before)"
        print(f"{number:>2} {'yes' if row['correct'] else 'NO ':<4}{row['query']}{change}")
        print(f"       wanted: {row['expected']}")
        print(f"       first:  {row['first'] or 'nothing'}")
        print(f"       {row['related_in_5']} of the first {row['shown_in_5']} are about it, "
              f"card {'fine' if row['card_ok'] else 'WRONG'} ({row['card'] or 'none'}), {row['ms']} ms")
        if row.get("gap") and not row["correct"]:
            print(f"       known gap: {row['gap']}")
    print("\n" + summary(rows))
    if before:
        print("before: " + summary(before))
    failed = [row["query"] for row in rows if not row["correct"]]
    print("Failed: " + (", ".join(failed) or "none"))


def summary(rows):
    right = sum(row["correct"] for row in rows)
    shown = sum(row["shown_in_5"] for row in rows)
    related = sum(row["related_in_5"] for row in rows)
    return (
        f"{right} of {len(rows)} right ({100 * right / len(rows):.0f}%), "
        f"{related} of {shown} results in the first five are about it ({100 * related / max(shown, 1):.0f}%), "
        f"{sum(row['card_ok'] for row in rows)} of {len(rows)} cards fine, "
        f"{statistics.mean(row['ms'] for row in rows):.1f} ms on average"
    )


def main():
    parser = argparse.ArgumentParser(description="Test the search with 20 known questions.")
    parser.add_argument("--save", help="write the result to this file")
    parser.add_argument("--compare", help="a result that was saved earlier")
    options = parser.parse_args()

    from app import create_app
    from app.services.search_service import search

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    with create_app().app_context():
        rows = [ask(search, question) for question in questions]
    before = json.loads(Path(options.compare).read_text(encoding="utf-8")) if options.compare else None
    show(rows, before)
    if options.save:
        Path(options.save).write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
