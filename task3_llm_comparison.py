import pandas as pd
import numpy as np
import json

from scipy.stats import spearmanr
from pathlib import Path

from llm import call_llm
from ollama_utils import call_ollama
from config import LLM_MODEL, OLLAMA_MODEL

Path("outputs").mkdir(exist_ok=True)


#load actual monthly averages
def load_ground_truth():

    df = pd.read_parquet(
        "outputs/neighbourhood_month.parquet"
    )

    actual = df.groupby("neighbourhood").agg(
        actual_avg=("total_incidents", "mean")
    ).reset_index()

    actual["actual_avg"] = actual["actual_avg"].round(2)

    assert len(actual) == 77

    return actual


#create prompts for both experiments
def create_prompts(actual, with_data):

    system_prompt = """
You are participating in a data analysis experiment.

Return only valid JSON.

Rate reported incident counts, not personal safety.
Do not use demographic characteristics.
Do not classify neighbourhoods as safe or dangerous.
"""

    names = "\n".join(actual["neighbourhood"])

    user_prompt = f"""
Estimate average monthly reported police incidents
in Chicago during 2022-2024.

For every neighbourhood below, provide:
- neighbourhood: exact neighbourhood name
- rating: integer from 1 (fewest incidents)
  to 5 (most incidents)
- estimated_incidents: estimated monthly count

Return a JSON object in this exact format:

{{
    "neighbourhoods": [
        {{
            "neighbourhood": "Example",
            "rating": 3,
            "estimated_incidents": 200
        }}
    ]
}}

Include every listed neighbourhood exactly once.
Do not include the example.
Do not invent neighbourhoods.

Neighbourhoods:
{names}
"""

    #attach actual data only for grounded experiment
    if with_data:

        user_prompt += f"""

Use the following actual monthly averages
to determine your ratings and estimates.

{actual.to_csv(index=False)}
"""

    else:

        user_prompt += """

No actual incident statistics are provided.
Use your existing knowledge to make estimates.
These values will be treated as LLM estimates.
"""

    return system_prompt, user_prompt


#parse and validate model response
def validate_response(answer, actual):

    cleaned = answer.strip()

    #remove markdown formatting if present
    if cleaned.startswith("```"):

        cleaned = cleaned.split("\n", 1)[1]
        cleaned = cleaned.rsplit("```", 1)[0]

    parsed = json.loads(cleaned)

    if not isinstance(parsed, dict):
        raise ValueError("Expected a JSON object")

    rows = parsed.get("neighbourhoods")

    if not isinstance(rows, list):
        raise ValueError("Missing neighbourhoods list")

    expected = set(actual["neighbourhood"])

    valid = []
    invented = []
    invalid = []
    duplicates = []
    seen = set()

    for row in rows:

        if not isinstance(row, dict):
            invalid.append(str(row))
            continue

        name = row.get("neighbourhood")

        if not isinstance(name, str):
            invalid.append(str(row))
            continue

        name = name.strip()

        if name not in expected:
            invented.append(name)
            continue

        if name in seen:
            duplicates.append(name)
            continue

        try:

            rating = row["rating"]
            estimate = row["estimated_incidents"]

            if isinstance(rating, bool):
                raise ValueError()

            if isinstance(estimate, bool):
                raise ValueError()

            rating = float(rating)
            estimate = float(estimate)

            if rating not in [1, 2, 3, 4, 5]:
                raise ValueError()

            if not np.isfinite(estimate) or estimate < 0:
                raise ValueError()

        except (KeyError, TypeError, ValueError):

            invalid.append(name)
            continue

        seen.add(name)

        valid.append({
            "neighbourhood": name,
            "rating": int(rating),
            "estimated_incidents": estimate
        })

    missing = sorted(expected - seen)

    predictions = pd.DataFrame(
        valid,
        columns=[
            "neighbourhood",
            "rating",
            "estimated_incidents"
        ]
    )

    validation = {
        "valid_count": len(valid),
        "missing": missing,
        "invented": sorted(set(invented)),
        "invalid": invalid,
        "duplicates": duplicates
    }

    return predictions, validation


#calculate evaluation metrics
def evaluate(actual, predictions, validation):

    comparison = actual.merge(
        predictions,
        on="neighbourhood",
        how="left"
    )

    matched = comparison.dropna(
        subset=["rating", "estimated_incidents"]
    ).copy()

    #calculate spearman correlation
    correlation = None

    if (
        len(matched) > 1
        and matched["rating"].nunique() > 1
        and matched["actual_avg"].nunique() > 1
    ):

        correlation = float(
            spearmanr(
                matched["rating"],
                matched["actual_avg"]
            ).statistic
        )

    #find actual top 5 neighbourhoods
    actual_top5 = set(
        actual.sort_values(
            ["actual_avg", "neighbourhood"],
            ascending=[False, True]
        ).head(5)["neighbourhood"]
    )

    #find predicted top 5 using estimated counts
    predicted_top5 = set(
        matched.sort_values(
            ["estimated_incidents", "neighbourhood"],
            ascending=[False, True]
        ).head(5)["neighbourhood"]
    )

    overlap = len(
        actual_top5.intersection(predicted_top5)
    )

    #calculate percentage error
    comparison["percentage_error"] = np.nan

    mask = (
        comparison["estimated_incidents"].notna()
        & (comparison["actual_avg"] > 0)
    )

    comparison.loc[mask, "percentage_error"] = (
        abs(
            comparison.loc[mask, "estimated_incidents"]
            - comparison.loc[mask, "actual_avg"]
        )
        / comparison.loc[mask, "actual_avg"]
        * 100
    )

    median_error = None

    if mask.any():
        median_error = float(
            comparison.loc[mask, "percentage_error"].median()
        )

    metrics = {
        "spearman_correlation": correlation,
        "top5_overlap": overlap,
        "median_percentage_error": median_error,
        "valid_neighbourhoods": validation["valid_count"],
        "coverage_pct": len(matched) / len(actual) * 100,
        "missing_count": len(validation["missing"]),
        "invented_count": len(validation["invented"]),
        "invalid_count": len(validation["invalid"]),
        "duplicate_count": len(validation["duplicates"]),
        "actual_top5": sorted(actual_top5),
        "predicted_top5": sorted(predicted_top5)
    }

    return comparison, metrics


#save experiment outputs
def save_results(answers, comparisons, all_metrics):

    with open(
        "outputs/t3_llm_answers.json",
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(answers, f, indent=2)

    if comparisons:

        combined = pd.concat(
            comparisons,
            ignore_index=True
        )

        combined.to_csv(
            "outputs/t3_comparison.csv",
            index=False
        )

    with open(
        "outputs/t3_metrics.txt",
        "w",
        encoding="utf-8"
    ) as f:

        for name, metrics in all_metrics.items():

            f.write(f"\n{name}\n")
            f.write("=" * 40 + "\n")

            for key, value in metrics.items():

                f.write(f"{key}: {value}\n")


def run_task3():

    actual = load_ground_truth()

    answers = {}
    comparisons = []
    all_metrics = {}

    models = [
        ("ERNIE", LLM_MODEL, call_llm),
        ("Llama", OLLAMA_MODEL, call_ollama)
    ]

    #run both models without data first
    #then repeat with actual data
    for with_data in [False, True]:

        condition = (
            "with_data" if with_data
            else "without_data"
        )

        for model_name, model_id, call_model in models:

            experiment = f"{model_name}_{condition}"

            print(f"\nRunning {experiment}...", flush=True)

            system_prompt, user_prompt = create_prompts(
                actual,
                with_data
            )

            answer = None

            try:

                #get model predictions
                answer = call_model(
                    system_prompt,
                    user_prompt
                )

                #validate json structure
                predictions, validation = validate_response(
                    answer,
                    actual
                )

                #evaluate predictions
                comparison, metrics = evaluate(
                    actual,
                    predictions,
                    validation
                )

                comparison["model"] = model_name
                comparison["model_id"] = model_id
                comparison["condition"] = condition

                comparisons.append(comparison)

                answers[experiment] = {
                    "model": model_id,
                    "condition": condition,
                    "system_prompt": system_prompt,
                    "user_prompt": user_prompt,
                    "raw_answer": answer,
                    "validation": validation
                }

                all_metrics[experiment] = metrics

                print(
                    json.dumps(metrics, indent=2)
                )

            except Exception as e:

                print(f"Experiment failed: {e}")

                answers[experiment] = {
                    "model": model_id,
                    "condition": condition,
                    "system_prompt": system_prompt,
                    "user_prompt": user_prompt,
                    "raw_answer": answer,
                    "error": str(e)
                }

                all_metrics[experiment] = {
                    "error": str(e)
                }

            #save after every experiment
            save_results(
                answers,
                comparisons,
                all_metrics
            )

    print("\nTask 3 experiments finished!")
    print("Check outputs for results and errors.")


if __name__ == "__main__":

    run_task3()