import requests
import json
import hashlib
import time

from pathlib import Path
from datetime import datetime, timezone

from config import OLLAMA_MODEL, OLLAMA_URL

#create cache folder
cache_dir = Path("cache/ollama")
cache_dir.mkdir(parents=True, exist_ok=True)


def call_ollama(system_prompt, user_prompt):

    #prepare request
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0,
            "num_ctx": 8192,
            "num_predict": 4096
        }
    }

    #create cache key
    cache_key = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True
        ).encode()
    ).hexdigest()

    cache_file = cache_dir / f"{cache_key}.json"

    #check cache
    if cache_file.exists():

        with open(cache_file, encoding="utf-8") as f:
            return json.load(f)["answer"]

    #call local model
    time.sleep(1)

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=600
    )

    if not response.ok:
        print("Ollama response:", response.text)

    response.raise_for_status()

    data = response.json()

    answer = data["message"]["content"]

    if not answer:
        raise ValueError("Ollama returned an empty answer")

    #save complete response
    result = {
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "model": OLLAMA_MODEL,
        "request": payload,
        "response": data,
        "answer": answer
    }

    with open(
        cache_file,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(result, f, indent=2)

    return answer