import os
from dotenv import load_dotenv
import json
from urllib.parse import urlparse # Import urlparse to extract domain names

# Load environment variables FIRST
load_dotenv()

from fastapi import FastAPI
from typing import List

app = FastAPI()

# Add CORS middleware
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import everything else
from .schemas import ChatRequest, ChatResponse, Cafe
from .llm_parse import llm_parse_query
from .search import geoapify_search_coffee
from .db import set_pref, get_prefs
from .schemas import RememberRequest, PrefsResponse
from .llm_explain import explain_selection

# ... (Health, Memory, and Helper functions remain the same) ...
@app.get("/healthz")
def healthz(): return {"status": "ok"}
@app.post("/remember")
def remember(body: RememberRequest):
    set_pref(body.session_id, body.key, body.value)
    return {"ok": True}
@app.get("/prefs/{session_id}", response_model=PrefsResponse)
def prefs(session_id: str):
    return PrefsResponse(session_id=session_id, preferences=get_prefs(session_id))
def apply_prefs_to_filters(parsed_filters, prefs: dict):
    if (not parsed_filters.tags) and isinstance(prefs.get("tags"), list): parsed_filters.tags = prefs["tags"]
    if parsed_filters.max_price_level is None and isinstance(prefs.get("max_price_level"), int): parsed_filters.max_price_level = prefs["max_price_level"]
    if parsed_filters.min_rating is None and isinstance(prefs.get("min_rating"), (int, float)): parsed_filters.min_rating = float(prefs["min_rating"])
    if parsed_filters.open_now is None and isinstance(prefs.get("open_now"), bool): parsed_filters.open_now = prefs["open_now"]
    if parsed_filters.radius_m is None and isinstance(prefs.get("radius_m"), int): parsed_filters.radius_m = prefs["radius_m"]
    return parsed_filters
KEYWORD_MAP = { "wifi": ["wifi", "wi-fi"], "quiet": ["quiet", "study"], "outlets": ["outlet", "power"], "spacious": ["spacious", "large"], "outdoor": ["patio", "outdoor"], "oat milk": ["oat milk"], "study": ["study", "homework"],}
def _normalize(text: str | None) -> str: return (text or "").lower()
def _haystack(cafe: Cafe) -> str: return " ".join([_normalize(cafe.name), _normalize(cafe.formatted_address), " ".join(_normalize(c) for c in (cafe.categories or []))])
def _tag_match_boost(hay: str, desired_tags: list[str]) -> float:
    boost = 0.0
    for t in desired_tags or []:
        kws = KEYWORD_MAP.get(t.lower(), [t.lower()])
        if any(kw in hay for kw in kws): boost += 0.8
    return boost
def score_place(cafe: Cafe, desired_tags: list[str]) -> float:
    score = 0.0
    if cafe.distance is not None: score += max(0.0, 2.0 - (cafe.distance / 1500.0))
    hay = _haystack(cafe)
    score += _tag_match_boost(hay, desired_tags)
    if any("coffee" in _normalize(c) for c in (cafe.categories or [])): score += 0.3
    return score

# ----------------------------
# Chat: Main endpoint
# ----------------------------
@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    parsed = await llm_parse_query(req.message)
    print("PARSED =>", parsed.model_dump())

    user_prefs = get_prefs(req.session_id)
    parsed.filters = apply_prefs_to_filters(parsed.filters, user_prefs)

    near_text = parsed.location.value if parsed.location.type == "text" else None
    ll_lat, ll_lng = (req.lat, req.lng) if parsed.location.type == "near_me" else (None, None)

    data = await geoapify_search_coffee(
        query="coffee", near=near_text, lat=ll_lat, lng=ll_lng,
        open_now=parsed.filters.open_now, limit=15
    )

    cafes: List[Cafe] = []
    GEOAPIFY_KEY = os.getenv("GEOAPIFY_API_KEY")

    for feature in data.get("features", []):
        props = feature.get("properties", {})
        
        if not props.get("name"):
            continue

        # --- NEW LOGO-BASED PHOTO LOGIC ---
        photos = []
        website = props.get("website") or props.get("datasource", {}).get("raw", {}).get("website")
        if website:
            try:
                # Extract the domain name (e.g., "pachamamacoffee.com")
                domain = urlparse(website).netloc
                if domain:
                    # Use a free logo API to get the company's logo
                    logo_url = f"https://logo.clearbit.com/{domain}"
                    photos.append(logo_url)
            except Exception as e:
                print(f"Could not parse URL '{website}': {e}")


        cafes.append(Cafe(
            name=props.get("name"),
            formatted_address=props.get("formatted"),
            lat=props.get("lat"),
            lng=props.get("lon"),
            url=website,
            categories=[c.replace("catering.cafe.", "").replace("catering.", "") for c in props.get("categories", [])],
            distance=props.get("distance"),
            photos=photos if photos else None,
        ))

    radius_m = parsed.filters.radius_m or 4000
    cafes = [c for c in cafes if (c.distance or 10**9) <= radius_m]

    desired = parsed.filters.tags or []
    cafes.sort(key=lambda c: score_place(c, desired), reverse=True)
    top = cafes[:8]

    loc_label = "your location" if (ll_lat is not None) else (near_text or "the search area")
    summary = await explain_selection(
        tags=parsed.filters.tags or [],
        max_price_level=parsed.filters.max_price_level,
        min_rating=parsed.filters.min_rating,
        open_now=parsed.filters.open_now,
        location_label=loc_label,
    )

    return ChatResponse(
        text=summary,
        cafes=top,
        preferences_applied={
            "tags": parsed.filters.tags, "max_price_level": parsed.filters.max_price_level,
            "min_rating": parsed.filters.min_rating, "open_now": parsed.filters.open_now,
            "radius_m": radius_m,
        },
    )
