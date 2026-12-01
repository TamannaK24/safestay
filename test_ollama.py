import json
from ollama_utils import call_ollama

answer = call_ollama(
    "You are a helpful assistant. Return valid JSON.",
    'Explain data aggregation using a JSON field called "answer".'
)

#validate json response
result = json.loads(answer)

print(json.dumps(result, indent=2))
print("\nOllama JSON test passed!")