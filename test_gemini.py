from gemini_utils import call_gemini

answer = call_gemini(
    "You are a helpful assistant. Return valid JSON.",
    'Explain data aggregation using a JSON field called "answer".'
)

print(answer)
