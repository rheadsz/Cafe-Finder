# app/schemas.py
from pydantic import BaseModel, Field
from typing import List, Optional

#schema is basically the shape of the data that the api accepts
#chatrequest is what users send to the api
#session_id is unique id for each user,
#message: what the user is asking for
#lat/long : location coordinates(optional) if user allows location access.

class ChatRequest(BaseModel):
    session_id: str = Field(..., description="Stable id for this user/device")
    message: str = Field(..., description="User's query")
    lat: Optional[float] = Field(None, description="Latitude if using geolocation")
    lng: Optional[float] = Field(None, description="Longitude if using geolocation")

#Cafe is information about each coffee shop
#basic info like name, address, rating, price level
#Location: lat/long, distance from user
#categories (like what kinda place it is )
class Cafe(BaseModel):
    name: str
    formatted_address: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    rating: Optional[float] = None
    price_level: Optional[int] = None  # 1..4 if available, else None
    url: Optional[str] = None
    categories: Optional[List[str]] = None
    distance: Optional[int] = None  # meters if provided
    photos: Optional[List[str]] = None  # list of photo URLs from Foursquare


#what the api sends back to the user
#text: friendly message explaining the results
#cafes: list of matching coffee shops
#preferences_applied: any user preferences that were used
class ChatResponse(BaseModel):
    text: str
    cafes: List[Cafe]
    preferences_applied: dict = {}


# app/schemas.py (append)
from typing import Any, Dict

class RememberRequest(BaseModel):
    session_id: str
    key: str               # e.g., "tags", "min_rating", "max_price_level", "open_now"
    value: Any             # JSON-serializable

class PrefsResponse(BaseModel):
    session_id: str
    preferences: Dict[str, Any]
