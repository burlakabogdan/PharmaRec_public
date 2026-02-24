
import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    print("Error: GOOGLE_API_KEY not found in environment.")
    exit(1)

genai.configure(api_key=api_key)

print("Listing available Gemini models...")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"- {m.name}")
except Exception as e:
    print(f"Error listing models: {e}")

print("\nTesting 'models/gemini-1.5-flash' (Known Baseline)...")
try:
    model = genai.GenerativeModel('models/gemini-1.5-flash')
    response = model.generate_content("Hello")
    print(f"Success! Response: {response.text}")
except Exception as e:
    print(f"Baseline failed: {e}")

print("\nTesting 'gemini-2.5-flash' (Target)...")
try:
    # Try various formats
    candidates = ["models/gemini-2.5-flash", "gemini-2.5-flash"]
    for name in candidates:
        print(f"Trying {name}...")
        try:
            model = genai.GenerativeModel(name)
            response = model.generate_content("Hello")
            print(f"Success with {name}!")
            break
        except Exception as e:
            print(f"Failed {name}: {e}")

except Exception as e:
    print(f"Target test failed: {e}")
