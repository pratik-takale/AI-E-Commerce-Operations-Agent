from groq import Groq
from app.config import settings

if not settings.GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is missing")

client = Groq(
    api_key=settings.GROQ_API_KEY,
    timeout=settings.LLM_TIMEOUT_SECONDS,
    max_retries=0,
)

response = client.chat.completions.create(
    model=settings.GROQ_MODEL,
    messages=[
        {
            "role": "system",
            "content": "You are an AI e-commerce assistant."
        },
        {
            "role": "user",
            "content": "What is your role?"
        }
    ],
    temperature=0.2,
    max_completion_tokens=512,
    reasoning_effort="low",
)

print("Groq API connected successfully")
print(response.choices[0].message.content)