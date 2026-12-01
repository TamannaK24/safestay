import requests
import json
import hashlib
import time
import re

from decimal import Decimal
from pathlib import Path
from datetime import datetime, timezone

from config import OPENROUTER_API_KEY
from config import LLM_MODEL, LLM_URL

#create llm cache folder
cache_dir = Path("cache/llm")
cache_dir.mkdir(parents=True, exist_ok=True)


def call_llm(system_prompt, user_prompt):

    if not OPENROUTER_API_KEY:
        raise ValueError("Missing OpenRouter API key")

    #prepare request
    payload = {
        "model": LLM_MODEL,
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
        "temperature": 0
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
            saved = json.load(f)

        return saved["answer"]

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    #retry temporary api failures
    for attempt in range(5):

        time.sleep(1)

        try:

            response = requests.post(
                LLM_URL,
                headers=headers,
                json=payload,
                timeout=120
            )

            #handle temporary server errors
            if response.status_code in [
                429, 500, 502, 503, 504
            ]:

                if attempt == 4:
                    response.raise_for_status()

                wait_time = 15 * (2 ** attempt)

                print(
                    f"API temporarily unavailable: "
                    f"{response.status_code}"
                )

                print(
                    f"Retrying in {wait_time} seconds...",
                    flush=True
                )

                time.sleep(wait_time)
                continue

            if not response.ok:
                print("API response:", response.text)

            response.raise_for_status()

            break

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ) as e:

            if attempt == 4:
                raise

            wait_time = 15 * (2 ** attempt)

            print(f"Connection error: {e}")

            print(
                f"Retrying in {wait_time} seconds...",
                flush=True
            )

            time.sleep(wait_time)

    #extract response
    data = response.json()

    answer = data["choices"][0]["message"]["content"]

    if not answer:
        raise ValueError("LLM returned an empty answer")

    #save complete response
    result = {
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "model": LLM_MODEL,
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


#extract numerical values from text
def extract_numbers(text):

    matches = re.findall(
        r"(?<!\d)[-+]?\d+(?:,\d{3})*(?:\.\d+)?",
        str(text)
    )

    return {
        Decimal(n.replace(",", ""))
        for n in matches
    }


#check if llm invented numbers
def check_numbers(answer, source_data):

    source_numbers = extract_numbers(source_data)
    answer_numbers = extract_numbers(answer)

    unsupported = answer_numbers - source_numbers

    return len(unsupported) == 0, sorted(
        str(n) for n in unsupported
    )