import csv
import sys
from pathlib import Path

from ai import ask, read_api_key
from llm_label import RULES_END, RULES_PATH, parse_items
from pick_test_posts import OUT_PATH as POSTS_PATH
from pick_test_posts import read_articles, read_jsonl

OUT_PATH = Path("data/processed/test_sheet.csv")
MODEL = "anthropic/claude-opus-5-5"

LABEL_RULE = (
    "You get a news article and a post written from it. "
    "Find every fact in the post, following the labelling rules above. "
    "For each one, say if it is correct (the article says the same), "
    "changed (the article says something different) "
    "or added (the article does not mention it). "
    "The same fact in another language or form is still correct, "
    'for example "October 21" and "21. oktobra". '
    'Return only a JSON array: [{"text": "...", "type": "...", "label": "...", "source": "..."}]. '
    '"text" is copied exactly from the post and "source" from the article. '
    "If the fact is added, source is empty."
)


def label_post(post, article, rules):
    messages = [
        {"role": "system", "content": f"{rules}\n\n{LABEL_RULE}"},
        {"role": "user", "content": f"ARTICLE:\n{article}\n\nPOST:\n{post['text']}"},
    ]
    return parse_items(ask(MODEL, messages))


def last_post():
    with OUT_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        return max((int(row["n"]) for row in csv.DictReader(f)), default=0)


def main():
    read_api_key()  # stops here if the key is missing

    posts = read_jsonl(POSTS_PATH)
    articles = read_articles()
    rules = RULES_PATH.read_text(encoding="utf-8").split(RULES_END)[0]

    # a finished sheet is never touched; one from a stopped run continues after its last post
    done = last_post() if OUT_PATH.exists() else 0
    if done >= len(posts):
        sys.exit(f"{OUT_PATH} is already finished")

    with OUT_PATH.open("a", encoding="utf-8-sig", newline="") as f:
        sheet = csv.writer(f)
        if f.tell() == 0:
            sheet.writerow(["n", "post", "article", "fact", "type", "label", "source"])

        for n, post in enumerate(posts[done:], done + 1):
            article = articles[post["slug"]]
            facts = label_post(post, article, rules)
            if facts is None:
                sys.exit(
                    f"could not read the reply for post {n}, run again to continue"
                )

            # one row with the texts, then one row per fact
            keys = ("text", "type", "label", "source")
            rows = [[n, "", "", *(fact.get(k, "") for k in keys)] for fact in facts]
            sheet.writerows([[n, post["text"], article], *rows])
            f.flush()
            print(f"{n}/{len(posts)}: {len(facts)} facts")

    print(f"saved {OUT_PATH}")


if __name__ == "__main__":
    main()
