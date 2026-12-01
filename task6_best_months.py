import pandas as pd
import calendar
from pathlib import Path

Path("outputs").mkdir(exist_ok=True)


#normalize values between 0 and 1
def normalize(series):

    minimum = series.min()
    maximum = series.max()

    if maximum == minimum:
        return series * 0

    return (
        (series - minimum)
        / (maximum - minimum)
    )


def best_months():

    #load temperature data
    temp = pd.read_csv(
        "data/city_temperature.csv"
    )

    #filter chicago temperatures from 2020-2024
    temp = temp[
        (temp["City"] == "Chicago")
        & (temp["State"] == "Illinois")
        & (temp["Country"] == "US")
        & (temp["Year"].between(2020, 2024))
    ].copy()

    #remove missing temperature values
    temp["AvgTemperature"] = pd.to_numeric(
        temp["AvgTemperature"],
        errors="coerce"
    )

    temp = temp[
        temp["AvgTemperature"] != -99
    ].dropna(subset=["AvgTemperature"])

    #calculate average temperature for each month
    monthly_temp = temp.groupby("Month").agg(
        avg_temperature=("AvgTemperature", "mean")
    ).reset_index()

    monthly_temp = monthly_temp.rename(
        columns={"Month": "month"}
    )

    #calculate distance from comfortable temperature
    monthly_temp["temperature_distance"] = abs(
        monthly_temp["avg_temperature"] - 70
    )

    #load task 1 incident statistics
    incidents = pd.read_parquet(
        "outputs/neighbourhood_month.parquet"
    )

    #calculate total city incidents per year and month
    city_totals = incidents.groupby(
        ["year", "month"]
    )["total_incidents"].sum().reset_index()

    #average monthly city totals across three years
    monthly_incidents = city_totals.groupby(
        "month"
    ).agg(
        avg_incidents=("total_incidents", "mean")
    ).reset_index()

    #combine weather and incident statistics
    results = monthly_temp.merge(
        monthly_incidents,
        on="month"
    )

    #normalize both measurements
    results["temperature_score"] = normalize(
        results["temperature_distance"]
    )

    results["incident_score"] = normalize(
        results["avg_incidents"]
    )

    #calculate weighted score
    results["final_score"] = (
        0.6 * results["temperature_score"]
        + 0.4 * results["incident_score"]
    )

    #add month names
    results["month_name"] = results["month"].apply(
        lambda month: calendar.month_name[month]
    )

    #rank months from best to worst
    results = results.sort_values(
        "final_score"
    ).reset_index(drop=True)

    results["rank"] = results.index + 1

    #organize columns
    results = results[
        [
            "rank",
            "month",
            "month_name",
            "avg_temperature",
            "temperature_distance",
            "avg_incidents",
            "temperature_score",
            "incident_score",
            "final_score"
        ]
    ]

    assert len(results) == 12

    return results.round(4)


if __name__ == "__main__":

    results = best_months()

    #save all monthly rankings
    results.to_csv(
        "outputs/t6_best_months.csv",
        index=False
    )

    print("CHICAGO MONTHLY RANKINGS\n")

    print(results.to_string(index=False))

    print("\nTOP 3 RECOMMENDED MONTHS")

    print(
        results.head(3)[
            [
                "rank",
                "month_name",
                "avg_temperature",
                "avg_incidents",
                "final_score"
            ]
        ].to_string(index=False)
    )

    print("\nScoring rule:")
    print("60% temperature comfort")
    print("40% reported incidents")
    print("Lower scores are better")

    print("\nTask 6 completed!")