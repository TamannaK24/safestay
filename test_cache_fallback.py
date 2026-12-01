from unittest.mock import patch
import requests

from datetime import date
from task4_hotels import get_hotel_rates

#simulate an unavailable api
with patch(
    "api_utils.requests.get",
    side_effect=requests.ConnectionError(
        "Simulated API outage"
    )
):

    result = get_hotel_rates(
        hotel_key="g35805-d9145578",
        check_in=date(2026, 12, 31),
        check_out=date(2027, 1, 3),
        guests=2,
        refresh=True
    )

    print("Cached:", result["cached"])
    print("Fallback:", result["fallback"])
    print("Retrieved at:", result["retrieved_at"])
    print("Cache age hours:", result["cache_age_hours"])
    print("Rates:", result["rates"])

    assert result["cached"] is True
    assert result["fallback"] is True

    print("\nCache fallback test passed!")