import pandas as pd

from task4_hotels import nearby_hotels

#load existing hotel results
hotels = pd.read_csv("outputs/t4_hotels.csv")

nearby_results = []
selected_count = 0

#find two hotels with nearby alternatives
for key in hotels["hotel_key"]:

    nearby = nearby_hotels(
        hotels,
        key,
        radius=2
    )

    if nearby.empty:
        continue

    nearby_results.append(nearby)

    selected_count += 1

    print("\nSelected hotel:")
    print(nearby["selected_hotel"].iloc[0])

    print("Nearby alternatives:", len(nearby))

    print(
        nearby[
            [
                "hotel_name",
                "neighbourhood",
                "distance_km",
                "cheapest_nightly",
                "within_budget"
            ]
        ].to_string(index=False)
    )

    if selected_count == 2:
        break

#save nearby results for both hotels
if selected_count == 2:

    combined = pd.concat(
        nearby_results,
        ignore_index=True
    )

    combined.to_csv(
        "outputs/t4_nearby.csv",
        index=False
    )

    print("\nNearby alternatives saved successfully!")

else:

    print("Could not find two hotels with alternatives")