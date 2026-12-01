import time
import json
from pathlib import Path
from datetime import datetime, timezone
from google import genai
from config import GEMINI_API_KEY

client = genai.Client(
    api_key=GEMINI_API_KEY
)

cache_file = Path("cache/gemini_models.json")

if cache_file.exists():
    saved = json.loads(
        cache_file.read_text(encoding="utf-8")
    )
    models = saved["models"]

else:
    time.sleep(1)

    models = [
        model.model_dump(mode="json")
        for model in client.models.list()
    ]

    cache_file.write_text(
        json.dumps({
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "models": models
        }, indent=2),
        encoding="utf-8"
    )

for model in models:
    name = model.get("name", "")

    if "flash" in name.lower():
        print(name)