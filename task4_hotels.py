import pandas as pd
import json
import math
import argparse

from pathlib import Path
from datetime import date, timedelta

from config import (
    XOTELO_LIST_URL,
    XOTELO_RATES_URL,
    HOTEL_LOCATION
)

from api_utils import (
    cached_request,
    cache_age_hours
)

from geo_utils import (
    load_boundaries,
    find_area,
    haversine
)

from task2_outlook import monthly_outlook

Path("outputs").mkdir(exist_ok=True)


#validate travel details
def validate_trip(check_in, nights, guests, budget):

    today = date.today()

    if check_in <= today:
        raise ValueError("Check-in must be in the future")

    if nights < 1:
        raise ValueError("Nights must be positive")

    if check_in + timedelta(days=nights) > (
        today + timedelta(days=330)
    ):
        raise ValueError(
            "Trip must be within about 11 months"
        )

    if guests < 1 or guests > 32:
        raise ValueError("Invalid number of guests")

    if not math.isfinite(budget) or budget <= 0:
        raise ValueError("Budget must be positive")


#retrieve hotels and their coordinates
def get_hotels(limit=60, refresh=False):

    hotels = []
    seen = set()
    offset = 0

    while len(hotels) < limit:

        params = {
            "location_key": HOTEL_LOCATION,
            "limit": 100,
            "offset": offset
        }

        response = cached_request(
            XOTELO_LIST_URL,
            params=params,
            refresh=refresh
        )

        result = response["data"]["result"]

        listings = result["list"]

        if not listings:
            break

        for hotel in listings:

            #only keep actual hotels
            if hotel.get("accommodation_type") != "Hotel":
                continue

            key = hotel.get("key")
            geo = hotel.get("geo") or {}

            if not key or key in seen:
                continue

            try:

                lat = float(geo["latitude"])
                lon = float(geo["longitude"])

                if not (
                    -90 <= lat <= 90
                    and -180 <= lon <= 180
                ):
                    continue

            except (KeyError, TypeError, ValueError):
                continue

            seen.add(key)

            hotels.append({
                "hotel_key": key,
                "hotel_name": hotel["name"],
                "latitude": lat,
                "longitude": lon,
                "hotel_url": hotel.get("url"),
                "listing_retrieved_at":
                    response["retrieved_at"]
            })

            if len(hotels) >= limit:
                break

        offset += len(listings)

        if offset >= result["total_count"]:
            break

    print(f"Retrieved {len(hotels)} hotels")

    if len(hotels) < limit:
        print("Warning: fewer hotels than requested")

    return pd.DataFrame(hotels)


#retrieve prices from every booking website
def get_hotel_rates(
    hotel_key,
    check_in,
    check_out,
    guests,
    refresh=False
):

    params = {
        "hotel_key": hotel_key,
        "chk_in": check_in.isoformat(),
        "chk_out": check_out.isoformat(),
        "currency": "USD",
        "rooms": 1,
        "adults": guests
    }

    response = cached_request(
        XOTELO_RATES_URL,
        params=params,
        refresh=refresh,
        max_attempts=2
    )

    result = response["data"]["result"]

    #verify returned dates and currency
    if (
        result.get("chk_in") != params["chk_in"]
        or result.get("chk_out") != params["chk_out"]
        or result.get("currency") != "USD"
    ):
        raise ValueError("Returned trip details do not match")

    rates = result.get("rates") or []

    valid_rates = []

    for rate in rates:

        try:

            price = float(rate["rate"])

            if not math.isfinite(price) or price <= 0:
                continue

        except (KeyError, TypeError, ValueError):
            continue

        valid_rates.append({
            "site": rate.get("name", "Unknown"),
            "rate": price,
            "tax": rate.get("tax")
        })

    valid_rates.sort(
        key=lambda rate: rate["rate"]
    )

    return {
        "rates": valid_rates,
        "retrieved_at": response["retrieved_at"],
        "cached": response["cached"],
        "fallback": response.get("fallback", False),
        "cache_age_hours": cache_age_hours(
            response["retrieved_at"]
        )
    }


#assign each hotel to a neighbourhood
def assign_neighbourhoods(hotels):

    boundaries = load_boundaries()

    areas = pd.read_csv(
        "data/community_areas.csv"
    )

    area_names = dict(zip(
        areas["community_area"],
        areas["neighbourhood"]
    ))

    hotels["community_area"] = hotels.apply(
        lambda row: find_area(
            row["longitude"],
            row["latitude"],
            boundaries
        ),
        axis=1
    )

    hotels["neighbourhood"] = (
        hotels["community_area"].map(area_names)
    )

    return hotels


#find hotels within a selected distance
def nearby_hotels(
    hotels,
    selected_key,
    radius=2
):

    selected = hotels[
        hotels["hotel_key"] == selected_key
    ]

    if selected.empty:
        raise ValueError("Selected hotel not found")

    selected = selected.iloc[0]

    nearby = hotels[
        hotels["hotel_key"] != selected_key
    ].copy()

    #calculate distance using haversine
    nearby["distance_km"] = nearby.apply(
        lambda row: haversine(
            selected["latitude"],
            selected["longitude"],
            row["latitude"],
            row["longitude"]
        ),
        axis=1
    )

    nearby = nearby[
        nearby["distance_km"] <= radius
    ].copy()

    nearby["selected_hotel"] = (
        selected["hotel_name"]
    )

    nearby["selected_hotel_key"] = selected_key

    nearby = nearby.sort_values(
        ["cheapest_nightly", "distance_km"],
        na_position="last"
    )

    nearby["distance_km"] = (
        nearby["distance_km"].round(3)
    )

    return nearby


#main hotel search
def search_hotels(
    check_in,
    nights,
    guests,
    budget,
    limit=60,
    refresh=False
):

    if isinstance(check_in, str):
        check_in = date.fromisoformat(check_in)

    validate_trip(
        check_in,
        nights,
        guests,
        budget
    )

    check_out = check_in + timedelta(days=nights)

    hotels = get_hotels(
        limit=limit,
        refresh=refresh
    )

    if hotels.empty:
        raise ValueError("No hotel listings returned")

    hotels = assign_neighbourhoods(hotels)

    #load selected month's incident statistics
    outlook = monthly_outlook(check_in.month)

    highest_areas = set(
        outlook.nlargest(
            5,
            "avg_incidents"
        )["community_area"]
    )

    hotels = hotels.merge(
        outlook[
            [
                "community_area",
                "avg_incidents",
                "avg_persons",
                "avg_property"
            ]
        ],
        on="community_area",
        how="left"
    )

    #identify hotels in the task 2 top five
    hotels["in_top5_incident_areas"] = (
        hotels["community_area"].isin(highest_areas)
    )

    rows = []

    for i, hotel in enumerate(
        hotels.to_dict("records"),
        start=1
    ):

        print(
            f"[{i}/{len(hotels)}] "
            f"{hotel['hotel_name']}",
            flush=True
        )

        hotel.update({
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat(),
            "nights": nights,
            "guests": guests,
            "nightly_budget": budget,
            "currency": "USD",
            "all_site_rates": "[]",
            "cheapest_site": None,
            "cheapest_nightly": None,
            "estimated_stay_total": None,
            "tax": None,
            "price_retrieved_at": None,
            "cached": False,
            "fallback": False,
            "cache_age_hours": None,
            "price_status": "unavailable",
            "price_error": None
        })

        try:

            result = get_hotel_rates(
                hotel["hotel_key"],
                check_in,
                check_out,
                guests,
                refresh=refresh
            )

            rates = result["rates"]

            hotel["all_site_rates"] = json.dumps(rates)

            hotel["price_retrieved_at"] = (
                result["retrieved_at"]
            )

            hotel["cached"] = result["cached"]
            hotel["fallback"] = result["fallback"]

            hotel["cache_age_hours"] = (
                result["cache_age_hours"]
            )

            if rates:

                cheapest = rates[0]

                hotel["cheapest_site"] = (
                    cheapest["site"]
                )

                hotel["cheapest_nightly"] = (
                    cheapest["rate"]
                )

                hotel["estimated_stay_total"] = round(
                    cheapest["rate"] * nights,
                    2
                )

                hotel["tax"] = cheapest["tax"]

                hotel["price_status"] = (
                    "cached_fallback"
                    if result["fallback"]
                    else "available"
                )

                print(
                    f"  ${cheapest['rate']:.2f}/night"
                    f" via {cheapest['site']}"
                )

            else:

                hotel["price_status"] = "no_rates"
                print("  No rates returned")

        except Exception as e:

            hotel["price_error"] = str(e)

            print(f"  Price unavailable: {e}")

        rows.append(hotel)

    results = pd.DataFrame(rows)

    results["cheapest_nightly"] = pd.to_numeric(
        results["cheapest_nightly"],
        errors="coerce"
    )

    #check nightly budget using base rates
    results["within_budget"] = (
        results["cheapest_nightly"].notna()
        & (results["cheapest_nightly"] <= budget)
    )

    results = results.sort_values(
        "cheapest_nightly",
        na_position="last"
    ).reset_index(drop=True)

    #find cheapest hotel within budget
    affordable = results[
        results["within_budget"]
    ]

    cheapest = (
        affordable.iloc[0]
        if not affordable.empty
        else None
    )

    #exclude the task 2 top five areas
    #also exclude hotels with unknown neighbourhoods
    alternatives = affordable[
        (~affordable["in_top5_incident_areas"])
        & affordable["neighbourhood"].notna()
    ]

    cheapest_outside_top5 = (
        alternatives.iloc[0]
        if not alternatives.empty
        else None
    )

    return results, cheapest, cheapest_outside_top5


#print selected hotel
def print_hotel(title, hotel):

    print(f"\n{title}")

    if hotel is None:
        print("No matching hotel found")
        return

    print("Hotel:", hotel["hotel_name"])
    print("Neighbourhood:", hotel["neighbourhood"])
    print("Booking site:", hotel["cheapest_site"])
    print("Nightly rate:", hotel["cheapest_nightly"])
    print("Stay total:", hotel["estimated_stay_total"])
    print("Retrieved at:", hotel["price_retrieved_at"])
    print("Cache age hours:", hotel["cache_age_hours"])
    print("Cached fallback:", hotel["fallback"])
    print("Prices exclude unverified taxes and fees")


def run_task4(
    check_in,
    nights,
    guests,
    budget,
    limit=60,
    refresh=False
):

    results, cheapest, outside_top5 = search_hotels(
        check_in,
        nights,
        guests,
        budget,
        limit,
        refresh
    )

    #save all hotel results
    results.to_csv(
        "outputs/t4_hotels.csv",
        index=False
    )

    print("\nHOTEL SEARCH SUMMARY")
    print("Total hotels:", len(results))
    print(
        "Hotels with prices:",
        results["cheapest_nightly"].notna().sum()
    )
    print(
        "Hotels within budget:",
        results["within_budget"].sum()
    )
    print(
        "Hotels with known neighbourhoods:",
        results["neighbourhood"].notna().sum()
    )
    print(
        "Cached fallbacks:",
        results["fallback"].sum()
    )

    print_hotel(
        "CHEAPEST HOTEL WITHIN BUDGET",
        cheapest
    )

    print_hotel(
        "CHEAPEST OUTSIDE TOP FIVE INCIDENT AREAS",
        outside_top5
    )

    #select two distinct hotels for nearby searches
    selected_keys = []

    for hotel in [cheapest, outside_top5]:

        if hotel is not None:

            key = hotel["hotel_key"]

            if key not in selected_keys:
                selected_keys.append(key)

    #ensure two separate hotels are tested
    for key in results["hotel_key"]:

        if len(selected_keys) >= 2:
            break

        if key not in selected_keys:
            selected_keys.append(key)

    nearby_results = []

    for key in selected_keys:

        nearby = nearby_hotels(
            results,
            key,
            radius=2
        )

        nearby_results.append(nearby)

        name = results.loc[
            results["hotel_key"] == key,
            "hotel_name"
        ].iloc[0]

        print(f"\nNEARBY ALTERNATIVES: {name}")

        print(
            nearby[
                [
                    "hotel_name",
                    "neighbourhood",
                    "distance_km",
                    "cheapest_nightly",
                    "within_budget"
                ]
            ].head(10).to_string(index=False)
        )

    if nearby_results:

        pd.concat(
            nearby_results,
            ignore_index=True
        ).to_csv(
            "outputs/t4_nearby.csv",
            index=False
        )

    print("\nReported incidents are not personal risk.")
    print("Hotel rates are quotes, not reservations.")
    print("Task 4 processing finished!")

    return results, cheapest, outside_top5


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--check-in",
        default=(
            date.today() + timedelta(days=30)
        ).isoformat()
    )

    parser.add_argument(
        "--nights",
        type=int,
        default=3
    )

    parser.add_argument(
        "--guests",
        type=int,
        default=2
    )

    parser.add_argument(
        "--budget",
        type=float,
        default=180
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=60
    )

    parser.add_argument(
        "--refresh",
        action="store_true"
    )

    args = parser.parse_args()

    run_task4(
        args.check_in,
        args.nights,
        args.guests,
        args.budget,
        args.limit,
        args.refresh
    )