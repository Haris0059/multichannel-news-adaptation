import json
import random
from pathlib import Path

from generate_posts import ARTICLES_PATH, CHANNELS, LANGUAGES
from generate_posts import OUT_PATH as POSTS_PATH
from inject_errors import OUT_PATH as INJECTED_PATH

OUT_PATH = Path("data/processed/test_posts.jsonl")
SEED = 42


def read_jsonl(path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def read_articles():
    """Title and content of each article, because a post can take facts from both."""
    return {
        a["slug"]: f"{a['title']}\n\n{a['content']}" for a in read_jsonl(ARTICLES_PATH)
    }


def main():
    posts = read_jsonl(POSTS_PATH)
    injected = read_jsonl(INJECTED_PATH)

    used = [p["source_id"] for p in injected]
    fact_rule = [p for p in posts if p["prompt"] == "fact_rule" and p["id"] not in used]
    no_rule = [p for p in posts if p["prompt"] == "no_rule"]

    rng = random.Random(SEED)

    chosen = []
    for group, amount in [(fact_rule, 6), (no_rule, 6), (injected, 5)]:
        for channel in CHANNELS:
            for language in LANGUAGES:
                box = [
                    p
                    for p in group
                    if p["channel"] == channel and p["lang"] == language
                ]
                chosen += rng.sample(box, amount)

    rng.shuffle(chosen)  # so the injected posts are not all at the end

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for post in chosen:
            f.write(json.dumps(post, ensure_ascii=False) + "\n")
    print(f"saved {len(chosen)} posts to {OUT_PATH}")


if __name__ == "__main__":
    main()
