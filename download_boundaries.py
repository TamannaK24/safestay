import json
import pandas as pd
from pathlib import Path
from config import BOUNDARIES_URL, SOCRATA_APP_TOKEN
from api_utils import cached_request

headers = {
    "X-App-Token": SOCRATA_APP_TOKEN
}

#download community boundaries
result = cached_request(
    BOUNDARIES_URL,
    params={"$limit": 100},
    headers=headers
)

geojson = result["data"]

Path("data").mkdir(exist_ok=True)

#save geographic boundaries
with open("data/chicago_boundaries.geojson", "w") as f:
    json.dump(geojson, f)

#extract community area names and ids
areas = []

for feature in geojson["features"]:

    properties = feature["properties"]

    areas.append({
        "community_area": int(properties["area_numbe"]),
        "neighbourhood": properties["community"].title()
    })

df = pd.DataFrame(areas)

df = df.sort_values("community_area")

#save neighbourhood lookup table
df.to_csv("data/community_areas.csv", index=False)

print(df.to_string(index=False))

print("\nTotal community areas:", len(df))
print("Retrieved at:", result["retrieved_at"])
print("From cache:", result["cached"])
print("Boundaries saved successfully!")