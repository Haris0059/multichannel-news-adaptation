import json
from pathlib import Path

from ai import ask, read_api_key

ARTICLES_PATH = Path("data/processed/cleaned.jsonl")
SPLIT_PATH = Path("data/split.json")
OUT_PATH = Path("data/processed/posts.jsonl")

MODEL = "anthropic/claude-haiku-5-5"
PROMPTS = ["fact_rule", "no_rule"]

CHANNELS = {
    "instagram": "an Instagram caption: 2 to 4 short sentences, a friendly tone, "
    "a few emojis and 3 to 5 hashtags at the end",
    "linkedin": "a LinkedIn post: 80 to 150 words, a professional tone, "
    "1 to 3 hashtags at the end",
    "website": "a website news summary: 40 to 70 words, a neutral tone, "
    "no emojis or hashtags",
}
LANGUAGES = {"en": "English", "bs": "Bosnian (Latin script)"}
FACT_RULE = (
    " Keep every name, organisation, place, date, time and number exactly as in the "
    "article. Do not add facts that are not in the article."
)


def build_prompt(article, channel, language, prompt):
    instruction = (
        f"Rewrite the IBU news article below as {CHANNELS[channel]}. "
        f"Write in {LANGUAGES[language]}. Return only the post text."
    )

    if prompt == "fact_rule":
        instruction += FACT_RULE

    return [
        {
            "role": "system",
            "content": "You write posts for International Burch University.",
        },
        {
            "role": "user",
            "content": f"{instruction}\n\nTitle: {article['title']}\n\n{article['content']}",
        },
    ]


def main():
    read_api_key()  # stops here if the key is missing, before the old file is emptied

    with SPLIT_PATH.open("r", encoding="utf-8") as f:
        test_slugs = set(json.load(f)["test"])

    with ARTICLES_PATH.open("r", encoding="utf-8") as f:
        articles = [json.loads(line) for line in f]

    articles = [a for a in articles if a["slug"] in test_slugs]
    # articles = articles[:5]  # testing purposes

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for article in articles:
            for prompt in PROMPTS:
                for channel in CHANNELS:
                    for language in LANGUAGES:
                        messages = build_prompt(article, channel, language, prompt)
                        text = ask(MODEL, messages)

                        post = {
                            "id": f"{article['slug']}__{channel}__{language}__{prompt}",
                            "slug": article["slug"],
                            "channel": channel,
                            "lang": language,
                            "model": MODEL,
                            "prompt": prompt,
                            "text": text,
                        }

                        f.write(json.dumps(post, ensure_ascii=False) + "\n")
                        print(post["id"])


if __name__ == "__main__":
    main()
