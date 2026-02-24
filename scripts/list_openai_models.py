import os

import openai
from dotenv import load_dotenv


def main():
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY not set in environment")

    client = openai.OpenAI(api_key=api_key)
    models = client.models.list()
    print("Available OpenAI models:")
    for m in models.data:
        print("-", m.id)


if __name__ == "__main__":
    main()
