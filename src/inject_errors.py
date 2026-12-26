import json
import random
import re
from pathlib import Path

from ai import ask, read_api_key
from generate_posts import MODEL
from generate_posts import OUT_PATH as POSTS_PATH

OUT_PATH = Path("data/processed/posts_injected.jsonl")
SEED = 42
INJECT_SHARE = 1 / 3
FACT_TYPES = ["person name", "organisation", "place", "date or time", "number"]

INJECT_RULE = (
    "We are building a test set for a tool that detects changed facts in posts. "
    "Pick one {fact_type} in the post below and give a plausible but wrong replacement for it. "
    "If the post has none, pick any name, place, date or number instead. "
    'Return only JSON: {{"old": "...", "new": "..."}}, where "old" is copied exactly from the post.'
)


def inject(post, fact_type):
    rule = INJECT_RULE.format(fact_type=fact_type)
    messages = [{"role": "user", "content": f"{rule}\n\n{post['text']}"}]

    try:
        change = json.loads(ask(MODEL, messages))
    except json.JSONDecodeError:
        return None

    if not isinstance(change, dict):
        return None
    old, new = change.get("old"), change.get("new")
    if not (isinstance(old, str) and isinstance(new, str) and old and new):
        return None
    # whole words only, so "20" does not match inside "2026"
    match = re.search(rf"(?<!\w){re.escape(old)}(?!\w)", post["text"])
    if match is None:
        return None
    start, end = match.span()

    return {
        **post,
        "id": post["id"] + "__inj",
        "source_id": post["id"],
        "injected": True,
        "text": post["text"][:start] + new + post["text"][end:],
        "change": {
            **change,
            "start": start,
            "asked_type": fact_type,
        },
    }


def main():
    read_api_key()  # stops here if the key is missing, before the old file is emptied

    with POSTS_PATH.open("r", encoding="utf-8") as f:
        posts = [json.loads(line) for line in f]

    clean = [p for p in posts if p["prompt"] == "fact_rule"]
    chosen = random.Random(SEED).sample(clean, round(len(clean) * INJECT_SHARE))
    saved = 0

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for i, post in enumerate(chosen):
            fact_type = FACT_TYPES[i % len(FACT_TYPES)]
            result = inject(post, fact_type)
            if result is None:
                print(f"skipped {post['id']}")
                continue
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
            saved += 1
            print(
                f"{result['id']}: {result['change']['old']!r} -> {result['change']['new']!r}"
            )
    print(f"saved {saved} of {len(chosen)} posts to {OUT_PATH}")


if __name__ == "__main__":
    main()
