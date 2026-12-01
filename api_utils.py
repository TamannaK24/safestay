import requests
import json
import hashlib
import time

from pathlib import Path
from datetime import datetime, timezone

CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(exist_ok=True)


def cached_request(
    url,
    params=None,
    headers=None,
    refresh=False,
    max_attempts=5
):

    #create cache key
    request_id = json.dumps({
        "url": url,
        "params": params
    }, sort_keys=True)

    cache_key = hashlib.sha256(
        request_id.encode()
    ).hexdigest()

    cache_file = CACHE_DIR / f"{cache_key}.json"

    saved = None

    #load existing cached response
    if cache_file.exists():

        with open(
            cache_file,
            "r",
            encoding="utf-8"
        ) as f:
            saved = json.load(f)

        if not refresh:

            saved["cached"] = True
            saved["fallback"] = False

            return saved

    #request updated data
    try:

        for attempt in range(max_attempts):

            time.sleep(1)

            try:

                response = requests.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=120
                )

                response.raise_for_status()

                data = response.json()

                #check api-level errors
                if isinstance(data, dict) and data.get("error"):
                    raise ValueError(str(data["error"]))

                break

            except (
                requests.RequestException,
                ValueError
            ) as e:

                if isinstance(e, requests.HTTPError):

                    if e.response.status_code not in [
                        408, 429, 500, 502, 503, 504
                    ]:
                        raise

                if attempt == max_attempts - 1:
                    raise

                wait_time = 5 * (2 ** attempt)

                print(f"API error: {e}")
                print(f"Retrying in {wait_time} seconds...")

                time.sleep(wait_time)

        #save successful response
        result = {
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "data": data,
            "cached": False,
            "fallback": False
        }

        with open(
            cache_file,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(result, f)

        return result

    except Exception as e:

        #use old data when live request fails
        if saved is not None:

            print(f"API unavailable: {e}")
            print("Using previously cached data")

            saved["cached"] = True
            saved["fallback"] = True
            saved["api_error"] = str(e)

            return saved

        raise


#calculate age of cached information
def cache_age_hours(retrieved_at):

    retrieved = datetime.fromisoformat(
        retrieved_at
    )

    now = datetime.now(timezone.utc)

    return round(
        (now - retrieved).total_seconds() / 3600,
        2
    )