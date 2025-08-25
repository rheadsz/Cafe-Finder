# app/llm_parse.py
import os
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import List, Optional
from dotenv import load_dotenv
load_dotenv()  # load variables from .env into os.environ

# Load your key from environment
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Define schema models
class ParsedFilters(BaseModel):
    tags: List[str] = []
    max_price_level: Optional[int] = None
    min_rating: Optional[float] = None
    open_now: Optional[bool] = None
    radius_m: Optional[int] = 4000

class ParsedLocation(BaseModel):
    type: str  # "near_me" or "text"
    value: Optional[str] = None

class ParseResult(BaseModel):
    intent: str
    location: ParsedLocation
    filters: ParsedFilters
    clarifying_question: Optional[str] = None

SCHEMA_SNIPPET = """
Return ONLY JSON with this exact schema:
{
  "intent": "find_cafes",
  "location": { "type": "near_me" | "text", "value": string|null },
  "filters": {
    "tags": string[],
    "max_price_level": 1|2|3|4|null,
    "min_rating": number|null,
    "open_now": true|false|null,
    "radius_m": number|null
  },
  "clarifying_question": string|null
}
Rules:
- If user says "near me", use {"type":"near_me","value":null}.
- Map "good/best/top" -> min_rating=4.2
- Map "under $/$$/$$$/$$$$" -> max_price_level=1..4
- Detect tags from: wifi, outlets, quiet, spacious, outdoor, oat milk, study.
- If location missing, set clarifying_question.
Output JSON only. No text, no markdown, no code fences.
"""

async def llm_parse_query(message: str) -> ParseResult:
    prompt = f"""User message: {message}

{SCHEMA_SNIPPET}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",   # cheap + fast
        messages=[
            {"role": "system", "content": "You are a parser that outputs JSON only."},
            {"role": "user", "content": prompt}
        ],
        temperature=0
    )

    text = response.choices[0].message.content.strip()
    return ParseResult.model_validate_json(text)
