import csv
import json
import re
import sys
from pathlib import Path

from label_posts import OUT_PATH as SHEET_PATH
from llm_label import LABELS as TYPES
from pick_test_posts import OUT_PATH as POSTS_PATH
from pick_test_posts import read_jsonl

OUT_PATH = Path("data/processed/test_set.jsonl")
LABELS = ["correct", "changed", "added"]


def find_fact(fact, text, spans):
    """Find the fact as a whole word, in a place no other fact has taken."""
    for match in re.finditer(rf"(?<![\w#]){re.escape(fact)}(?!\w)", text):
        start, end = match.span()
        if all(end <= s["start"] or start >= s["end"] for s in spans):
            return start, end
    return None


def main():
    posts = read_jsonl(POSTS_PATH)
    with SHEET_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        rows = [{**row, "row": i} for i, row in enumerate(csv.DictReader(f), 2)]

    test_set = []
    numbers = {str(n) for n in range(1, len(posts) + 1)}
    problems = [
        f"row {r['row']}: {r['fact']} has n = {r['n']!r}"
        for r in rows
        if r["fact"] and r["n"] not in numbers
    ]
    for n, post in enumerate(posts, 1):
        facts = [r for r in rows if r["n"] == str(n) and r["fact"]]
        # longest first, so "IBU" does not take the place of "IBU Library"
        facts.sort(key=lambda r: len(r["fact"]), reverse=True)

        spans = []
        for r in facts:
            place = find_fact(r["fact"], post["text"], spans)
            if place is None or r["type"] not in TYPES or r["label"] not in LABELS:
                problems.append(f"row {r['row']}: {r['fact']} {r['type']} {r['label']}")
                continue
            spans.append(
                {
                    "start": place[0],
                    "end": place[1],
                    "text": r["fact"],
                    "type": r["type"],
                    "label": r["label"],
                }
            )

        test_set.append(
            {
                "id": post["id"],
                "channel": post["channel"],
                "lang": post["lang"],
                "model": post["model"],
                "prompt": post["prompt"],
                "injected": post.get("injected", False),
                "spans": sorted(spans, key=lambda s: s["start"]),
            }
        )

    if problems:
        sys.exit("fix these rows in the sheet first:\n" + "\n".join(problems))

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for post in test_set:
            f.write(json.dumps(post, ensure_ascii=False) + "\n")
    print(f"saved {len(test_set)} posts to {OUT_PATH}")


if __name__ == "__main__":
    main()
