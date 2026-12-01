import json
import hashlib
import time
from pathlib import Path
from datetime import datetime, timezone

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, GEMINI_MODEL

cache_dir = Path("cache/gemini")
cache_dir.mkdir(parents=True, exist_ok=True)


def call_gemini(system_prompt, user_prompt):

    #prepare request
    payload = {
        "model": GEMINI_MODEL,
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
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

    #check cache first
    if cache_file.exists():

        with open(cache_file, encoding="utf-8") as f:
            return json.load(f)["answer"]

    client = genai.Client(
        api_key=GEMINI_API_KEY
    )

    time.sleep(1)

    #call gemini
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0,
            response_mime_type="application/json"
        )
    )

    answer = response.text

    #save response
    result = {
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "request": payload,
        "response": response.model_dump(mode="json"),
        "answer": answer
    }

    with open(
        cache_file,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(result, f, indent=2)

    if not answer:
        raise ValueError("Gemini returned an empty answer")

    return answer