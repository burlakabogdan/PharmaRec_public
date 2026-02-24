
import os
from litellm import completion
from dotenv import load_dotenv

load_dotenv()

# Ensure API key is set for LiteLLM
if os.getenv("GOOGLE_API_KEY"):
    os.environ["GEMINI_API_KEY"] = os.getenv("GOOGLE_API_KEY")

models_to_test = [
    "gemini/models/gemini-2.5-flash", 
    "gemini/gemini-2.5-flash"
]

print("Testing LiteLLM with Gemini...")

for model in models_to_test:
    print(f"\n--- Testing model: {model} ---")
    try:
        response = completion(
            model=model,
            messages=[{"role": "user", "content": "Hello"}],
            safety_settings=[
                {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_MEDICAL", "threshold": "BLOCK_NONE"}
            ]
        )
        print(f"Success! Content: {response.choices[0].message.content}")
    except Exception as e:
        print(f"Failed: {e}")
