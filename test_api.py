import json
from config import INCIDENT_URL, SOCRATA_APP_TOKEN
from api_utils import cached_request

#socrata app token
headers = {
    "X-App-Token": SOCRATA_APP_TOKEN
}

#request five records from 2022-2024
params = {
    "$limit": 5,
    "$where": "year between 2022 and 2024",
    "$order": "id ASC"
}

#call the api
result = cached_request(
    INCIDENT_URL,
    params=params,
    headers=headers
)

#print results
print("Retrieved at:", result["retrieved_at"])
print("From cache:", result["cached"])
print("Number of records:", len(result["data"]))

print(json.dumps(result["data"], indent=2))