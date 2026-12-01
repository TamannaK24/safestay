import requests
from config import OPENROUTER_API_KEY

headers = {
    "Authorization": f"Bearer {OPENROUTER_API_KEY}"
}

response = requests.get(
    "https://openrouter.ai/api/v1/models",
    headers=headers,
    timeout=30
)

response.raise_for_status()

models = response.json()["data"]

#print free models
print("Available free models:\n")

for model in models:
    if model["id"].endswith(":free"):
        print(model["id"])