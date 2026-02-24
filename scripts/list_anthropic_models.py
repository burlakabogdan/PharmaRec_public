import os

from anthropic import Anthropic
from dotenv import load_dotenv


def main():
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise SystemExit("ANTHROPIC_API_KEY not set in environment")

    client = Anthropic(api_key=api_key)
    models = client.models.list()
    print("Available Anthropic models:")
    for m in models.data:
        print("-", m.id)


if __name__ == "__main__":
    main()
