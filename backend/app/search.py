import os
import httpx
import time
import asyncio
from typing import Optional, Dict, Any, Tuple, List

# --- Caching Setup ---
CACHE: Dict[str, Tuple[float, Any]] = {}
CACHE_DURATION_SECONDS = 300  # Cache results for 5 minutes

# --- Geoapify API Configuration ---
GEOAPIFY_KEY = os.getenv("GEOAPIFY_API_KEY")
PLACES_BASE = "https://api.geoapify.com/v2/places"
GEOCODE_BASE = "https://api.geoapify.com/v1/geocode/search"

async def geocode_location(location_text: str) -> Optional[Tuple[float, float]]:
    """Converts a text location into latitude and longitude using Geoapify."""
    assert GEOAPIFY_KEY, "GEOAPIFY_API_KEY not set"
    params = { "text": location_text, "apiKey": GEOAPIFY_KEY, "limit": 1 }
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.get(GEOCODE_BASE, params=params)
            r.raise_for_status()
            data = r.json()
            if data.get("features"):
                feature = data["features"][0]
                lon, lat = feature["properties"]["lon"], feature["properties"]["lat"]
                print(f"✅ Geocoded '{location_text}' to ({lat}, {lon})")
                return lat, lon
            print(f"⚠️ Could not geocode '{location_text}'. No features found.")
            return None
        except httpx.HTTPStatusError as e:
            print(f"Error geocoding '{location_text}': {e}")
            return None

async def geoapify_search_coffee(
    query: str = "coffee",
    near: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    open_now: Optional[bool] = None,
    limit: int = 15,
) -> Dict:
    cache_key = f"{query}:{near}:{lat}:{lng}:{open_now}:{limit}"
    if cache_key in CACHE:
        timestamp, cached_data = CACHE[cache_key]
        if time.time() - timestamp < CACHE_DURATION_SECONDS:
            print(f"✅ Returning response for '{cache_key}' from cache.")
            return cached_data
        else:
            del CACHE[cache_key]

    print(f"⚡️ Processing search for '{cache_key}'.")
    assert GEOAPIFY_KEY, "GEOAPIFY_API_KEY not set in .env file"
    
    search_lat, search_lng = lat, lng
    if near and (search_lat is None or search_lng is None):
        coords = await geocode_location(near)
        if coords:
            search_lat, search_lng = coords
    
    params = {
        "categories": "catering.cafe,catering.cafe.coffee_shop",
        "apiKey": GEOAPIFY_KEY,
        "limit": limit,
        # --- FIX: Request details and photos in the initial search call ---
        "features": "details,details.wiki_and_media"
    }
    
    if search_lat is not None and search_lng is not None:
        params["filter"] = f"circle:{search_lng},{search_lat},40000"
        params["bias"] = f"proximity:{search_lng},{search_lat}"
    else:
        print("⚠️ No location could be determined, falling back to Sacramento.")
        params["filter"] = "circle:-121.4944,38.5816,40000"
        params["bias"] = "proximity:-121.4944,38.5816"

    if open_now:
        params["conditions"] = "named,open_now"

    async with httpx.AsyncClient(timeout=20) as client:
        try:
            r = await client.get(PLACES_BASE, params=params)
            r.raise_for_status()
            data = r.json()

            # The photo data is now included directly in the response,
            # so we no longer need the second API call.

            CACHE[cache_key] = (time.time(), data)
            print(f"Cache updated for '{cache_key}'.")
            return data
        except httpx.HTTPStatusError as e:
            print(f"Error calling Geoapify API: {e}")
            return {"features": []}
