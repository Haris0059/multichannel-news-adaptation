import csv
from pathlib import Path

from ai import ask
from llm_label import ARTICLES_PATH, RULES_END, RULES_PATH, parse_items
from pick_test_posts import OUT_PATH as POSTS_PATH
from pick_test_posts import read_jsonl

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
    return parse_items(ask(MODEL, messages)) or []


def main():
    posts = read_jsonl(POSTS_PATH)
    articles = {
        a["slug"]: f"{a['title']}\n\n{a['content']}" for a in read_jsonl(ARTICLES_PATH)
    }
    rules = RULES_PATH.read_text(encoding="utf-8").split(RULES_END)[0]

    # "x" stops if the sheet already exists, so a checked sheet is never overwritten
    with OUT_PATH.open("x", encoding="utf-8-sig", newline="") as f:
        sheet = csv.writer(f)
        sheet.writerow(["n", "post", "article", "fact", "type", "label", "source"])

        for n, post in enumerate(posts, 1):
            article = articles[post["slug"]]
            facts = label_post(post, article, rules)

            # one row with the texts, then one row per fact
            sheet.writerow([n, post["text"], article])
            for fact in facts:
                sheet.writerow(
                    [
                        n,
                        "",
                        "",
                        fact["text"],
                        fact["type"],
                        fact["label"],
                        fact["source"],
                    ]
                )
            print(f"{n}/{len(posts)}: {len(facts)} facts")

    print(f"saved {OUT_PATH}")


if __name__ == "__main__":
    main()
