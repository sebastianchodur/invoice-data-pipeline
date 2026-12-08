"""
Basic Claude API call from Python.

Sends one question to Claude Haiku 5.5 with a system prompt that sets the
role (purchasing assistant at a manufacturing company) and the answer format
(bullet points, at most 50 words), then prints the answer and token usage.
Comparing effort "low" and "high" showed how effort changes answer length and
cost; a short format in the system prompt cut output from 460 to 159 tokens.

Run:  uv run learning/learn_01_llm_basics.py
"""

import os
from dotenv import load_dotenv
import anthropic

load_dotenv()
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment

response = client.messages.create(
    model=MODEL,
    max_tokens=2000,
    # effort replaces temperature (no longer accepted by the API):
    # low = fast and cheap, high = more reasoning
    output_config={"effort": "low"},
    system=(
        "Si asistent nákupného oddelenia výrobnej firmy. Odpovedáš po slovensky, "
        "v odrážkach a najviac 50 slovami."
    ),
    messages=[
        {"role": "user", "content": "Aké 3 údaje z faktúry sú najdôležitejšie pre účtovníctvo a prečo?"},
    ],
)

# the response can also contain a thinking block, so keep only text blocks
print("".join(b.text for b in response.content if b.type == "text"))
print("\n--- spotreba ---")
print("vstupné tokeny:", response.usage.input_tokens)
print("výstupné tokeny:", response.usage.output_tokens)
