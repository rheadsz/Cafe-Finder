# app/llm_explain.py
import os
from typing import List, Optional
from openai import OpenAI

async def explain_selection(
    tags: List[str],
    max_price_level: Optional[int],
    min_rating: Optional[float],
    open_now: Optional[bool],
    location_label: str
) -> str:
    # Create OpenAI client when function is called (after env vars are loaded)
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    # Build a short, grounded prompt (no hallucinations)
    bullets = []
    if tags: bullets.append(f"tags: {', '.join(tags)}")
    if max_price_level: bullets.append(f"price <= {'$'*max_price_level}")
    if min_rating: bullets.append(f"rating >= {min_rating}")
    if open_now: bullets.append("open now")
    details = "; ".join(bullets) or "general coffee places"

    prompt = (
        f"User is searching for cafés near {location_label}. "
        f"Filters applied: {details}. "
        "Write a single friendly sentence (max 22 words) explaining why these results were shown. "
        "Be specific but concise. No emojis."
    )

    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role":"system","content":"You are concise and factual. One sentence only."},
            {"role":"user","content":prompt}
        ],
        temperature=0.3
    )
    return resp.choices[0].message.content.strip()
