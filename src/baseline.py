import json
import re
from pathlib import Path

from compare import article_lang, compare_facts
from normalize import MONTHS, fold
from pick_test_posts import OUT_PATH as POSTS_PATH
from pick_test_posts import read_jsonl

ARTICLES_PATH = Path("data/processed/cleaned.jsonl")
OUT_PATH = Path("results/predictions/baseline.jsonl")

MONTH = "|".join(MONTHS)  # january|jan|januar|... in English and Bosnian
DATE = re.compile(
    rf"\b(?:{MONTH})\s+\d{{1,2}}(?:,?\s+\d{{4}})?\b"  # October 21, 2026
    rf"|\b\d{{1,2}}\.?\s+(?:{MONTH})\b(?:\s+\d{{4}})?"  # 21. oktobra 2026
    r"|\b(?:19|20)\d{2}\b"  # 2026
)
TIME = re.compile(r"\b\d{1,2}:\d{2}\b")  # 18:30
NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?\b")  # 50 or 2,5
NAME = re.compile(r"[A-ZČĆŠŽĐ]\w+(?: [A-ZČĆŠŽĐ]\w+)+")  # two or more capitalised words

# a name with one of these in it is an organisation, any other name is a person
ORG_WORDS = ["universit", "univerzitet", "facult", "fakultet", "department", "odsjek"]


def name_type(name):
    if any(word in fold(name) for word in ORG_WORDS):
        return "ORG"
    return "PERSON"


def extract(text):
    facts = []

    def add(match, fact_type):
        start, end = match.span()
        # skip it if an earlier rule already took this place
        if all(end <= f["start"] or start >= f["end"] for f in facts):
            facts.append(
                {
                    "text": text[start:end],
                    "type": fact_type,
                    "start": start,
                    "end": end,
                }
            )

    # month names are stored in lowercase without č, ć, š, ž, đ, so dates need fold()
    for match in DATE.finditer(fold(text)):
        add(match, "DATE")
    for match in TIME.finditer(text):
        add(match, "TIME")
    for match in NUMBER.finditer(text):
        add(match, "NUMBER")
    for match in NAME.finditer(text):
        add(match, name_type(match.group()))
    return facts


def main():
    articles = {
        a["slug"]: f"{a['title']}\n\n{a['content']}" for a in read_jsonl(ARTICLES_PATH)
    }
    posts = read_jsonl(POSTS_PATH)

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for post in posts:
            article = articles[post["slug"]]
            spans = compare_facts(
                extract(article),
                extract(post["text"]),
                post["lang"],
                article_lang(article),
            )
            for s in spans:
                del s["value"]  # only needed for the comparison
            f.write(
                json.dumps({"id": post["id"], "spans": spans}, ensure_ascii=False)
                + "\n"
            )
    print(f"saved predictions for {len(posts)} posts to {OUT_PATH}")


if __name__ == "__main__":
    main()
