import os

import google.generativeai as genai
from dotenv import load_dotenv


def main():
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise SystemExit("GOOGLE_API_KEY not set in environment")

    genai.configure(api_key=api_key)
    models = genai.list_models()
    print("Available Google (Gemini) models:")
    for m in models:
        # Показуємо тільки моделі, що підтримують generateContent
        if "generateContent" in getattr(m, "supported_generation_methods", []):
            print("-", m.name)


if __name__ == "__main__":
    main()
