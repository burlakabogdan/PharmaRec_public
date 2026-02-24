import os

import groq
from dotenv import load_dotenv


def main():
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise SystemExit("GROQ_API_KEY not set in environment")

    client = groq.Groq(api_key=api_key)
    models = client.models.list()
    print("Available Groq models:")
    for m in models.data:
        print("-", m.id)


if __name__ == "__main__":
    main()
