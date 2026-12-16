import sys
from pathlib import Path

import requests

API_URL = "https://ai.haris.rip/api/v1/chat/completions"
ENV_PATH = Path(".env")


def read_api_key():
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if line.startswith("AI_KEY="):
                return line.removeprefix("AI_KEY=").strip()
    sys.exit("put AI_KEY=... in .env")


def ask(model, messages, **options):
    headers = {"Authorization": f"Bearer {read_api_key()}"}
    body = {"model": model, "messages": messages, **options}
    response = requests.post(API_URL, headers=headers, json=body, timeout=360)
    response.raise_for_status()

    return response.json()["choices"][0]["message"]["content"].strip()
