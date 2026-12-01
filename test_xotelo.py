import json

from api_utils import cached_request
from config import XOTELO_LIST_URL, HOTEL_LOCATION

#request 5 chicago hotels
params = {
    "location_key": HOTEL_LOCATION,
    "offset": 0,
    "limit": 5
}

response = cached_request(
    XOTELO_LIST_URL,
    params=params
)

data = response["data"]

print(json.dumps(data, indent=2))

print("\nRetrieved at:", response["retrieved_at"])
print("Cached:", response["cached"])