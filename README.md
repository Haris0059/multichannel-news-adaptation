# Multichannel News Adaptation

Detecting changed names, dates and numbers in LLM rewrites of IBU news. 
Developed as part of the Natural Language Processing course at International Burch University (Fall 2026).

## Setup
Requires Python 3.12.

```bash
git clone https://github.com/Haris0059/multichannel-news-adaptation.git
cd multichannel-news-adaptation
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pre-commit install
```

Activate the venv again in every new terminal.

## Pipeline

Each step reads the previous step's file and writes its own. Green steps are our own work, grey steps are external models or services, and dashed steps are not written yet.

```mermaid
flowchart LR
    CMS[(IBU CMS<br/>GraphQL API)]:::ext --> F[fetch_articles.py] --> C[clean.py] --> S[split.py]
    S -- 25 test articles --> G[generate_posts.py<br/>300 posts] --> I[inject_errors.py<br/>50 posts with one error]
    HAI[Claude Haiku 5.5]:::ext -.-> G
    HAI -.-> I
    G --> P[pick_test_posts.py<br/>102 posts]
    I --> P
    P --> LP[label_posts.py<br/>correct / changed / added] --> H[team check] --> T[build_test_set.py]
    OPUS[Claude Opus 5.5]:::ext -.-> LP
    S -- 116 train articles --> L[llm_label.py<br/>NER training data]
    LLM[7 LLMs:<br/>Claude, GPT and Gemini]:::ext -.-> L
    L --> N[NER fine-tuning<br/>XLM-R / BERTić]
    PT[pretrained XLM-R, BERTić]:::ext -.-> N
    P --> B[baseline.py<br/>regex + capitalised words]
    P --> N
    B --> CMP[normalize.py + compare.py<br/>correct / changed / added]
    N --> CMP
    CMP --> E[evaluate.py<br/>P/R/F1 per type, channel, language]
    T --> E
    class F,C,S,G,I,P,LP,L,CMP,E,T,B,N own
    class H todo
    classDef own fill:#d4edda,stroke:#2e7d32,color:#000
    classDef todo fill:#d4edda,stroke:#2e7d32,color:#000,stroke-dasharray:5 5
    classDef ext fill:#eeeeee,stroke:#757575,color:#000
```

All models are called through `src/ai.py`, the only file that knows about the API.

**Status (22.12.2026):** every script is written and has run. The team check of the 102 test posts is still to do, so `data/processed/test_set.jsonl` and `results/evaluation/` are still the old version (60 older posts). The files in `results/predictions/` are new.

Stages and owners are in `docs/pipeline.md`.

## Data

Article text and generated posts are not committed, because IBU's terms forbid redistribution. The test set and the NER labels, which contain only the facts and not the full texts, are committed. Rebuild everything from the repo root:

```bash
python src/fetch_articles.py   # data/raw/articles_<date>.json, 166 articles
python src/clean.py            # data/processed/cleaned.jsonl
python src/split.py            # data/split.json, 70/15/15 by article, seed 42
python src/analyze.py          # results/figures/
```

## API key

The scripts that use a model need a key for Haris's API. Put it in a gitignored `.env` file in the repo root: `AI_KEY=sk-hr-...`.

## Posts and test set

Download `posts.jsonl` and `posts_injected.jsonl` from the team Drive into `data/processed/`. Only run the first two scripts to make new ones: they cost API usage and replace the old files.

```bash
python src/generate_posts.py    # 25 test articles x 3 channels x 2 languages x 2 prompts = 300 posts
python src/inject_errors.py     # puts one wrong fact into 50 of the fact-rule posts
python src/pick_test_posts.py   # data/processed/test_posts.jsonl, 102 posts, no API
python src/label_posts.py       # data/processed/test_sheet.csv, one row per fact
```

- **Prompts:** `fact_rule` tells the model to keep every fact exactly as in the article, `no_rule` does not. Comparing them shows whether the instruction helps.
- **Injected errors:** Haiku picks one fact and a wrong replacement, and the script swaps it in the text. The requested fact type rotates, so the errors are not mostly dates.
- **Test posts:** 36 posts with the fact rule, 36 without and 30 with an injected error, the same number from every channel and language. Posts with injected errors are left out when we measure how often the model changes facts.

`label_posts.py` asks Claude Opus 5.5 to mark every fact as `correct`, `changed` or `added`. It never changes a finished sheet, and after a stop it continues with the posts that are missing. Then we check the sheet by hand, following `docs/labelling_rules.md`:

1. Fix a wrong `type` or `label`, or delete a row that is not a fact.
2. Read the post and add a row for every fact the model missed, with the same `n` and the fact copied exactly from the post.
3. Check every `correct` label against the article.

## NER training data

```bash
python src/llm_label.py                            # label the 116 train articles with every model in MODELS
python src/llm_label.py google/gemini-4-hydrogen   # or with one model
```

Labels are saved per model in `data/processed/llm_labels/`. Run it again after a stop or a failed call and it continues with the articles that are missing. Seven models have labelled all 116 train articles: Opus 5.5, Sonnet 5.6, Gemini 4 Hydrogen, Gemini 4 Neon, Gemini Helium, GPT-6.1 Sol and GPT-6.3 Astra. The Sonnet 5.5 file is from the first version and is not used.

```bash
python src/ner_data.py             # keep the facts that at least 4 of the 7 models agree on
python src/ner_train.py xlmr       # or bertic
python src/ner_predict.py xlmr     # or bertic
```

If XLM-R runs out of memory on a 6 GB GPU, train it with `PYTORCH_ALLOC_CONF=expandable_segments:True python src/ner_train.py xlmr`.

## Evaluation

```bash
python src/evaluate.py   # results/evaluation/metrics.csv, rates.csv, errors.csv
pytest                   # tests for normalisation, comparison and evaluation
```

`evaluate.py` compares every file in `results/predictions/` with `data/processed/test_set.jsonl`.
