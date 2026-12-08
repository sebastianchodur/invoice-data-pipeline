"""
Učenie 1: základné volanie LLM cez API.

Čo si vyskúšaš:
- system prompt (rola a pravidlá pre model)
- user message (samotná otázka)
- temperature (0 = stabilné odpovede, 1 = kreatívnejšie)
- koľko tokenov volanie stálo

Spustenie:  uv run learn_01_llm_basics.py
"""

import os
from dotenv import load_dotenv
import anthropic

load_dotenv()
MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5")
client = anthropic.Anthropic()  # kľúč si načíta sám z ANTHROPIC_API_KEY

response = client.messages.create(
    model=MODEL,
    max_tokens=2000,
    # temperature už API neprijíma (od verzie 2026-10-21). Namiesto nej sa
    # nastavuje effort: low = rýchle a lacné, high = model viac premýšľa.
    output_config={"effort": "low"},
    system="Si asistent nákupného oddelenia výrobnej firmy. Odpovedáš stručne po slovensky, odpovedaj v odrážkach a max. 50 slovami napísať najviac 50 slovami.",
    messages=[
        {"role": "user", "content": "Aké 3 údaje z faktúry sú najdôležitejšie pre účtovníctvo a prečo?"},
    ],
)

# odpoveď môže obsahovať aj blok premýšľania, preto berieme len textové bloky
print("".join(b.text for b in response.content if b.type == "text"))
print("\n--- spotreba ---")
print("vstupné tokeny:", response.usage.input_tokens)
print("výstupné tokeny:", response.usage.output_tokens)

# ÚLOHA: zmeň effort na "high" a spusti 2x. Porovnaj odpovede a počet výstupných tokenov.
# ÚLOHA: zmeň system prompt tak, aby model odpovedal v odrážkach a max. 50 slovami.

