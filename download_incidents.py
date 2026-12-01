import pandas as pd
from pathlib import Path
from config import INCIDENT_URL, SOCRATA_APP_TOKEN
from api_utils import cached_request

#create raw data folder
raw_dir = Path("data/raw_incidents_weekly")
raw_dir.mkdir(parents=True, exist_ok=True)

headers = {
    "X-App-Token": SOCRATA_APP_TOKEN
}

columns = [
    "id",
    "date",
    "primary_type",
    "description",
    "community_area",
    "fbi_code",
    "latitude",
    "longitude"
]

limit = 2000
total = 0

start = pd.Timestamp("2022-01-01")
end_date = pd.Timestamp("2025-01-01")

#download one week at a time
while start < end_date:

    end = min(
        start + pd.Timedelta(days=7),
        end_date
    )

    offset = 0
    page = 1

    print(
        f"\nDownloading {start.date()} to {end.date()}...",
        flush=True
    )

    while True:

        params = {
            "$select": ",".join(columns),
            "$where": (
                f"date >= '{start.isoformat()}' "
                f"AND date < '{end.isoformat()}'"
            ),
            "$limit": limit,
            "$offset": offset,
            "$order": "date ASC, id ASC"
        }

        result = cached_request(
            INCIDENT_URL,
            params=params,
            headers=headers
        )

        records = result["data"]

        if not records:
            break

        #convert to dataframe
        df = pd.DataFrame(records)
        df = df.reindex(columns=columns)
        df = df.astype("string")

        #save as parquet
        filename = f"{start.date()}_{page:03d}.parquet"

        df.to_parquet(
            raw_dir / filename,
            index=False
        )

        total += len(records)

        print(
            f"Page {page}: {len(records):,} records | "
            f"Total: {total:,} | "
            f"Cached: {result['cached']}",
            flush=True
        )

        if len(records) < limit:
            break

        offset += limit
        page += 1

    #move to next week
    start = end

print("\nDownload complete!")
print(f"Total records: {total:,}")
print(f"Saved to: {raw_dir}")