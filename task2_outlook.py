import pandas as pd
import calendar

from pathlib import Path
from llm import call_llm, check_numbers

#load task 1 results
DATA_PATH = "outputs/neighbourhood_month.parquet"

Path("outputs").mkdir(exist_ok=True)


def monthly_outlook(month):

    if month not in range(1, 13):
        raise ValueError("Month must be between 1 and 12")

    df = pd.read_parquet(DATA_PATH)

    #select requested month
    selected = df[df["month"] == month]

    #calculate monthly averages across 3 years
    outlook = selected.groupby(
        ["community_area", "neighbourhood"]
    ).agg(
        avg_incidents=("total_incidents", "mean"),
        avg_persons=("persons_incidents", "mean"),
        avg_property=("property_incidents", "mean"),
        avg_other=("other_incidents", "mean")
    ).reset_index()

    #calculate average across all 36 months
    baseline = df.groupby(
        "community_area"
    )["total_incidents"].mean().reset_index()

    baseline = baseline.rename(
        columns={
            "total_incidents": "overall_monthly_avg"
        }
    )

    #combine selected month and overall averages
    outlook = outlook.merge(
        baseline,
        on="community_area"
    )

    #calculate percentage of city incidents
    city_total = outlook["avg_incidents"].sum()

    outlook["city_share_pct"] = (
        outlook["avg_incidents"] / city_total
    ) * 100

    #calculate seasonal change
    outlook["seasonal_ratio"] = (
        outlook["avg_incidents"]
        / outlook["overall_monthly_avg"]
    )

    return outlook.round(2)


def rank_neighbourhoods(outlook):

    #5 areas with most reported incidents
    highest = outlook.nlargest(
        5, "avg_incidents"
    ).copy()

    highest["ranking"] = "Most reported incidents"

    #5 areas with greatest seasonal change
    seasonal = outlook.nlargest(
        5, "seasonal_ratio"
    ).copy()

    seasonal["ranking"] = "Largest seasonal increase"

    #5 areas with fewest reported incidents
    lowest = outlook.nsmallest(
        5, "avg_incidents"
    ).copy()

    lowest["ranking"] = "Fewest reported incidents"

    #combine all 15 rows
    rankings = pd.concat(
        [highest, seasonal, lowest],
        ignore_index=True
    )

    return rankings


def generate_summary(rankings, month):

    month_name = calendar.month_name[month]

    #convert statistics to csv text
    source_data = rankings.to_csv(index=False)

    system_prompt = """
You are SafeStay, a responsible travel assistant.

Summarize the supplied historical reported incident data.

Rules:
- Only use facts and numbers from the supplied CSV.
- Do not invent statistics.
- Do not calculate new numerical values.
- Do not call neighbourhoods safe or dangerous.
- Explain that reported incident counts are not
  individual visitor risk.
- Explain the seasonal ratio when relevant.
- Keep the summary concise.
"""

    user_prompt = f"""
Summarize Chicago's neighbourhood outlook for {month_name}.

The data is based on incident reports from 2022-2024.

Here are the calculated statistics:

{source_data}
"""

    #allow one retry if validation fails
    for attempt in range(2):

        prompt = user_prompt

        if attempt == 1:
            prompt += (
                "\nYour previous answer failed the "
                "number check. Copy numeric values "
                "exactly from the CSV."
            )

        try:

            answer = call_llm(
                system_prompt,
                prompt
            )

            passed, unsupported = check_numbers(
                answer,
                user_prompt
            )

            if passed:
                print("LLM number check: PASSED")
                return answer

            print(
                "LLM number check: FAILED",
                unsupported
            )

        except Exception as e:
            print("LLM error:", e)
            break

    #fallback if llm fails
    return (
        "AI summary unavailable. "
        "Please refer to the calculated outlook table. "
        "Reported incident counts do not measure "
        "individual visitor risk."
    )


def run_task2(month):

    month_name = calendar.month_name[month]

    print(f"\nMonthly outlook: {month_name}")

    outlook = monthly_outlook(month)

    rankings = rank_neighbourhoods(outlook)

    #save complete outlook table
    outlook.to_csv(
        f"outputs/t2_outlook_{month}.csv",
        index=False
    )

    #display selected neighbourhoods
    print(rankings.to_string(index=False))

    #generate grounded explanation
    summary = generate_summary(rankings, month)

    print("\nLLM summary:")
    print(summary)

    #save summary
    with open(
        f"outputs/t2_summary_{month}.md",
        "w",
        encoding="utf-8"
    ) as f:

        f.write(f"# Chicago outlook: {month_name}\n\n")
        f.write(summary)

        f.write(
            "\n\nSource: Chicago Police incident "
            "reports, 2022-2024, processed in Task 1."
        )

    return outlook, rankings, summary


if __name__ == "__main__":

    #generate results for two months
    run_task2(7)
    run_task2(12)

    print("\nTask 2 processing finished!")