import json

from datetime import date, timedelta
from api_utils import cached_request
from config import XOTELO_RATES_URL

#set trip details
check_in = date.today() + timedelta(days=30)
check_out = check_in + timedelta(days=3)

#prepare api parameters
params = {
    "hotel_key": "g35805-d9145578",
    "chk_in": check_in.isoformat(),
    "chk_out": check_out.isoformat(),
    "currency": "USD",
    "rooms": 1,
    "adults": 2
}

#get hotel prices
response = cached_request(
    XOTELO_RATES_URL,
    params=params
)

#print complete response
print("Hotel: LondonHouse Chicago")
print("Check-in:", check_in)
print("Check-out:", check_out)

print(json.dumps(response["data"], indent=2))

print("\nRetrieved at:", response["retrieved_at"])
print("Cached:", response["cached"])