# Pipeline

Draft · 22.11.2026 · Abdurrahman, updated 17.12.2026 by Haris

How an IBU article becomes a score. Solid boxes are written; dashed boxes are still to do.

```mermaid
flowchart TD
    cms[(IBU CMS<br/>GraphQL API)]
    fetch[fetch_articles.py<br/>raw articles]
    clean[clean.py<br/>cleaned.jsonl]
    split[split.py<br/>train / val / test by article]
    analyze[analyze.py<br/>charts]

    rules[labelling_rules.md<br/>6 fact types]
    llmlabel[llm_label.py<br/>LLM labels on train]
    finetune[NER fine-tuning]

    generate[generate_posts.py + inject_errors.py<br/>channels × EN/BS × 2 prompts<br/>+ injected errors]
    pick[pick_test_posts.py<br/>102 posts]
    label[label_posts.py<br/>Opus 5.5 labels every fact]
    testset[team check + build_test_set.py<br/>test set]
    baseline[baseline.py<br/>regex + capitalised words]
    predict[predictions<br/>one file per method]

    normalize[normalize.py<br/>comparable values]
    compare[compare.py<br/>correct / changed / added]
    evaluate[evaluate.py<br/>P / R / F1, change rates, error list]
    errors[error analysis]

    cms --> fetch --> clean --> split
    clean --> analyze
    split -- train --> llmlabel
    rules --> llmlabel --> finetune
    rules --> label
    split -- test --> generate --> pick --> label --> testset
    pick --> baseline
    pick --> finetune
    baseline --> predict
    finetune --> predict
    predict --> normalize --> compare --> evaluate
    testset --> evaluate
    evaluate --> errors

    classDef todo stroke-dasharray: 5 5
    class testset,baseline,predict,finetune,errors todo
```

## Stages and owners

| Stage | Files | Owner | Status |
| --- | --- | --- | --- |
| Data: fetch, clean, split, analysis | `src/fetch_articles.py`, `src/clean.py`, `src/split.py`, `src/analyze.py` | Haris | Done |
| Annotation schema | `docs/labelling_rules.md` | Fadil | v0.2 draft, 3 open questions |
| LLM labels for NER training | `src/llm_label.py` | Fadil | Opus 5.5, Sonnet 5.5 and GPT-6.1 Sol done (116 articles each); Gemini 4 Hydrogen at 82 of 116. Uses `src/ai.py` since 17.12 |
| NER fine-tuning | | Fadil | To do |
| API calls | `src/ai.py` | Haris | Done, used by every script that calls a model |
| Post generation and injected errors | `src/generate_posts.py`, `src/inject_errors.py` | Haris | Done: 300 posts and 50 with one injected error, by Claude Haiku 5.5 |
| Test set | `src/pick_test_posts.py`, `src/label_posts.py`, `src/build_test_set.py` → `data/processed/test_set.jsonl` | Haris, checked by all | 102 posts picked; labelling tested on 6 posts, full run planned for 19–20.12; team check and `build_test_set.py` to do. The committed file is still v1 (60 older posts) |
| Baseline | `src/baseline.py` | Haris | To do; the first version was removed and is being rewritten |
| Normalisation, comparison, evaluation | `src/normalize.py`, `src/name_tables.py`, `src/compare.py`, `src/evaluate.py` | Abdurrahman | Done, 197 tests. Bosnian names matched to English since 21.12; the NER predictions need a rerun |
| Annotation, cross-review, error analysis | | All | To do |

## What flows between stages

- A **fact** is a span `{text, type, start, end}` with one of PERSON, ORG, LOC, DATE, TIME, NUMBER.
- Each method finds facts in the source article and in the post. `compare.py` labels every post fact as `correct`, `changed` or `added`.
- `evaluate.py` scores those labels against the test set, where `changed` and `added` are the errors to catch. It also reports how often each prompt changes facts, leaving out the posts with injected errors.
- Most source articles are English. Four are Bosnian, so `compare_facts` takes the source language as an argument.
