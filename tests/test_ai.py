import logging
from dotenv import load_dotenv

from src.core.ai_client import Provider

load_dotenv()
logging.basicConfig(level=logging.INFO)

from src.core.ai_client import ask_ai, default_providers

#TEST 1: print from each provider in order (anthropic, groq, gemini, openrouter)
print("--- Each provider alone ---")
for p in default_providers():
    try:
        print(p.name, "->", ask_ai("Reply with exactly one word: hello", providers=[p]))
    except Exception as e:
        print(p.name, "FAILED:", e)

#TEST 2: full chain should work meaning only groq should answer here
print("\n--- Full chain ---")
print(ask_ai("Reply with exactly one word: hello"))

#TEST 3: broken first link should send it to the next ai in the chain
print("\n--- Failover ---")
broken = Provider("broken", "https://api.groq.com/openai/v1", "not-a-real-key",
                  "llama-3.3-70b-versatile")
print(ask_ai("Reply with exactly one word: hello",
             providers=[broken] + default_providers()))