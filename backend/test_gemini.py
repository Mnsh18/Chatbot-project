from llm.gemini import generate_response

prompt = "Explain what Retrieval-Augmented Generation (RAG) is in simple words."

answer = generate_response(prompt)

print("Gemini Response:")
print(answer)