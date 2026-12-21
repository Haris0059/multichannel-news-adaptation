import json
import sys
from pathlib import Path

from transformers import pipeline

from compare import compare_facts

ARTICLES_PATH = Path("data/processed/cleaned.jsonl")
POSTS_PATHS = [
    Path("data/processed/posts.jsonl"),
    Path("data/processed/posts_injected.jsonl"),
]
EDGE_CHARS = " .,;:!?\"'()“”„"


def read_jsonl(path):
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def extract(ner, text):
    """Facts the model finds, paragraph by paragraph, with positions in the whole text."""
    facts, offset = [], 0
    for paragraph in text.split("\n"):
        for e in ner(paragraph) if paragraph.strip() else []:
            start, end = offset + e["start"], offset + e["end"]
            # the model sometimes includes a space or comma at the edge of a fact
            while start < end and text[start] in EDGE_CHARS:
                start += 1
            while end > start and text[end - 1] in EDGE_CHARS:
                end -= 1
            if start < end:
                facts.append(
                    {
                        "text": text[start:end],
                        "type": e["entity_group"],
                        "start": start,
                        "end": end,
                    }
                )
        offset += len(paragraph) + 1
    return facts


def article_lang(text):
    # a handful of the source articles are in Bosnian; short ones can have no "je"
    words = text.lower().split()
    bosnian = sum(words.count(w) for w in ("je", "i", "u", "za"))
    return "bs" if bosnian > words.count("the") else "en"


def main():
    # run as "python src/ner_predict.py xlmr" or "python src/ner_predict.py bertic"
    key = sys.argv[1] if len(sys.argv) > 1 else "xlmr"
    out_path = Path(f"results/predictions/ner_{key}.jsonl")

    # "first": a word gets the tag of its first piece, the same way we trained
    ner = pipeline(
        "token-classification", model=f"models/ner-{key}", aggregation_strategy="first"
    )
    articles = {a["slug"]: a["content"] for a in read_jsonl(ARTICLES_PATH)}
    posts = [post for path in POSTS_PATHS for post in read_jsonl(path)]

    article_facts = {}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for n, post in enumerate(posts, 1):
            slug = post["slug"]
            if slug not in article_facts:
                article_facts[slug] = extract(ner, articles[slug])
            results = compare_facts(
                article_facts[slug],
                extract(ner, post["text"]),
                post["lang"],
                article_lang(articles[slug]),
            )
            spans = [
                {k: r[k] for k in ("start", "end", "text", "type", "label", "source")}
                for r in results
            ]
            f.write(
                json.dumps({"id": post["id"], "spans": spans}, ensure_ascii=False)
                + "\n"
            )
            if n % 50 == 0:
                print(f"{n}/{len(posts)} posts")

    print(f"saved predictions for {len(posts)} posts to {out_path}")


if __name__ == "__main__":
    main()
