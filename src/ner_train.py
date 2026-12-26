import json
import sys
from pathlib import Path

from transformers import (
    AutoModelForTokenClassification,
    AutoTokenizer,
    DataCollatorForTokenClassification,
    Trainer,
    TrainingArguments,
)

TRAIN_PATH = Path("data/processed/ner_train.jsonl")
# run as "python src/ner_train.py xlmr" or "python src/ner_train.py bertic"
MODELS = {"xlmr": "FacebookAI/xlm-roberta-base", "bertic": "classla/bcms-bertic"}
TYPES = ["PERSON", "ORG", "LOC", "DATE", "TIME", "NUMBER"]
TAGS = ["O"] + [f"{prefix}-{t}" for t in TYPES for prefix in ("B", "I")]
EPOCHS = 3
SEED = 42


def encode(example, tokenizer):
    """Split words into subword tokens; only the first token of each word keeps its tag."""
    enc = tokenizer(
        example["words"], is_split_into_words=True, truncation=True, max_length=512
    )
    labels, previous = [], None
    for word_id in enc.word_ids():
        if word_id is None or word_id == previous:
            labels.append(-100)  # -100 is ignored when the model computes its error
        else:
            labels.append(TAGS.index(example["tags"][word_id]))
        previous = word_id
    enc["labels"] = labels
    return dict(enc)


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "xlmr"
    model_name, model_dir = MODELS[key], Path(f"models/ner-{key}")

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    with TRAIN_PATH.open("r", encoding="utf-8") as f:
        examples = [encode(json.loads(line), tokenizer) for line in f]

    model = AutoModelForTokenClassification.from_pretrained(
        model_name,
        num_labels=len(TAGS),
        id2label=dict(enumerate(TAGS)),
        label2id={tag: i for i, tag in enumerate(TAGS)},
    )
    args = TrainingArguments(
        output_dir=str(model_dir),
        num_train_epochs=EPOCHS,
        per_device_train_batch_size=16,
        gradient_checkpointing=True,  # slower, but long paragraphs fit on a 6 GB GPU
        learning_rate=5e-5,
        seed=SEED,
        save_strategy="no",
        logging_steps=10,
        report_to="none",
    )
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=examples,
        data_collator=DataCollatorForTokenClassification(tokenizer),
    )
    trainer.train()

    trainer.save_model(str(model_dir))
    tokenizer.save_pretrained(str(model_dir))
    print(f"saved model trained on {len(examples)} paragraphs to {model_dir}")


if __name__ == "__main__":
    main()
