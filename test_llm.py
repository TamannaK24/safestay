from llm import call_llm

answer = call_llm(
    "You are a helpful assistant. Answer briefly.",
    "What is the purpose of data aggregation?"
)

print(answer)