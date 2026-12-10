import json
import random
from pathlib import Path

from generate_posts import OUT_PATH as POSTS_PATH
from generate_posts import call_model
from llm_label import read_api_key

OUT_PATH = Path("data/processed/posts_injected.jsonl")
SEED = 42
INJECT_SHARE = 1 / 3

INJECT_RULE = (
    "We are building a test set for a tool that detects changed facts in posts. "
    "Pick one name, organisation, place, date, time or number in the post below "
    "and give a plausible but wrong replacement for it. "
    'Return only JSON: {"old": "...", "new": "..."}, where "old" is copied exactly from the post.'
)


def inject(post, api_key):
    messages = [{"role": "user", "content": f"{INJECT_RULE}\n\n{post['text']}"}]

    try:
        change = json.loads(call_model(messages, api_key))
    except json.JSONDecodeError:
        return None

    if change["old"] not in post["text"]:
        return None

    return {
        **post,
        "id": post["id"] + "__inj",
        "source_id": post["id"],
        "injected": True,
        "text": post["text"].replace(change["old"], change["new"], 1),
        "change": {**change, "start": post["text"].index(change["old"])},
    }


def main():
    api_key = read_api_key()

    with POSTS_PATH.open("r", encoding="utf-8") as f:
        posts = [json.loads(line) for line in f]

    clean = [p for p in posts if p["prompt"] == "fact_rule"]
    chosen = random.Random(SEED).sample(clean, round(len(clean) * INJECT_SHARE))
    saved = 0

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for post in chosen:
            result = inject(post, api_key)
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
