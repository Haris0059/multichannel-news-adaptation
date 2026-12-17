import json
import re
from collections import Counter
from pathlib import Path

ARTICLES_PATH = Path("data/processed/cleaned.jsonl")
LABELS_DIR = Path("data/processed/llm_labels")
OUT_PATH = Path("data/processed/ner_train.jsonl")
MIN_VOTES = 2


def agreed_spans():
    """Facts that at least MIN_VOTES models marked at the same place with the same type."""
    votes = Counter()
    for path in LABELS_DIR.glob("*.jsonl"):
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                record = json.loads(line)
                for s in record["spans"]:
                    votes[(record["id"], s["start"], s["end"], s["type"])] += 1

    spans = {}
    for (slug, start, end, fact_type), n in votes.items():
        if n >= MIN_VOTES:
            spans.setdefault(slug, []).append((start, end, fact_type))
    return spans


def bio_tags(text, offset, spans):
    """Split one paragraph into words and tag each word B-TYPE, I-TYPE or O."""
    words, tags = [], []
    for m in re.finditer(r"\w+|[^\w\s]", text):
        position = offset + m.start()
        tag = "O"
        for start, end, fact_type in spans:
            if start <= position < end:
                tag = ("B-" if position == start else "I-") + fact_type
        words.append(m.group())
        tags.append(tag)
    return words, tags


def main():
    spans = agreed_spans()
    with ARTICLES_PATH.open("r", encoding="utf-8") as f:
        articles = {a["slug"]: a["content"] for a in map(json.loads, f)}

    examples = 0
    with OUT_PATH.open("w", encoding="utf-8") as f:
        for slug, article_spans in spans.items():
            # one example per paragraph, so each one is short enough for the model
            offset = 0
            for paragraph in articles[slug].split("\n"):
                words, tags = bio_tags(paragraph, offset, article_spans)
                if words:
                    f.write(
                        json.dumps({"words": words, "tags": tags}, ensure_ascii=False)
                        + "\n"
                    )
                    examples += 1
                offset += len(paragraph) + 1

    print(f"saved {examples} paragraphs from {len(spans)} articles to {OUT_PATH}")


if __name__ == "__main__":
    main()
