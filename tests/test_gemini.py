import os
from dotenv import load_dotenv
from google import genai

load_dotenv(override=True)

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"]
)

model = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

print("Using model:", model)

response = client.models.generate_content(
    model=model,
    contents="Say hello to Twiggy Genie"
)

print(response.text)
print("Gemini generation successful")