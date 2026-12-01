import os
import sys
from pathlib import Path
import pandas as pd

#fix windows spark issues
os.environ["SPARK_LOCAL_HOSTNAME"] = "localhost"
os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"
os.environ["PYSPARK_PYTHON"] = sys.executable

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import Window
from pyspark.sql.types import IntegerType

from geo_utils import load_boundaries, find_area

#create spark session
spark = (
    SparkSession.builder
    .appName("SafeStayTask1")
    .master("local[2]")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.driver.bindAddress", "127.0.0.1")
    .config("spark.sql.shuffle.partitions", "16")
    .config("spark.ui.showConsoleProgress", "false")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

Path("outputs").mkdir(exist_ok=True)

summary = []

#record cleaning results
def log(message):
    print(message, flush=True)
    summary.append(message)


#read parquet files individually
files = sorted(
    Path("data/raw_incidents_weekly").glob("*.parquet")
)

paths = [
    file.resolve().as_posix()
    for file in files
]

df = spark.read.parquet(*paths).cache()

original_count = df.count()

log("TASK 1: CHICAGO INCIDENT DATA")
log(f"Parquet files: {len(paths)}")
log(f"Original records: {original_count}")


#helper for counting removed records
def cleaning_step(old_df, new_df, label):
    old_count = old_df.count()

    new_df = new_df.cache()
    new_count = new_df.count()

    log(
        f"{label}: removed "
        f"{old_count - new_count} records"
    )

    log(f"Remaining records: {new_count}")

    old_df.unpersist()

    return new_df


#step 1: remove duplicate reports
df = cleaning_step(
    df,
    df.dropDuplicates(["id"]),
    "Duplicate removal"
)


#step 2: validate dates
df = cleaning_step(
    df,
    df.withColumn(
        "incident_date",
        F.expr("try_cast(date as timestamp)")
    ).filter(
        (F.col("incident_date").isNotNull())
        & (F.col("incident_date") >= "2022-01-01")
        & (F.col("incident_date") < "2025-01-01")
    ),
    "Missing or invalid dates"
)


#step 3: validate community areas
df = cleaning_step(
    df,
    df.withColumn(
        "community_area",
        F.expr("try_cast(community_area as int)")
    ).filter(
        F.col("community_area").between(1, 77)
    ),
    "Invalid community areas"
)


#step 4: validate coordinates
df = cleaning_step(
    df,
    df.withColumn(
        "latitude",
        F.expr("try_cast(latitude as double)")
    ).withColumn(
        "longitude",
        F.expr("try_cast(longitude as double)")
    ).filter(
        F.col("latitude").between(-90, 90)
        & F.col("longitude").between(-180, 180)
    ),
    "Missing or invalid coordinates"
)


#step 5: check chicago boundaries
boundaries = spark.sparkContext.broadcast(
    load_boundaries()
)


def geographic_area(lon, lat):
    return find_area(
        lon,
        lat,
        boundaries.value
    )


area_udf = F.udf(
    geographic_area,
    IntegerType()
)

df = cleaning_step(
    df,
    df.withColumn(
        "geographic_area",
        area_udf("longitude", "latitude")
    ).filter(
        F.col("geographic_area").isNotNull()
    ),
    "Coordinates outside Chicago boundaries"
)


#keep reported community area for aggregation
mismatches = df.filter(
    F.col("community_area")
    != F.col("geographic_area")
).count()

log(f"Community area coordinate mismatches: {mismatches}")


#step 6: join neighbourhood names
lookup = pd.read_csv("data/community_areas.csv")

areas = spark.createDataFrame(lookup)

df = cleaning_step(
    df,
    df.join(
        F.broadcast(areas),
        on="community_area",
        how="inner"
    ),
    "Unmatched community area names"
)


#step 7: classify incident types
persons = [
    "HOMICIDE",
    "ASSAULT",
    "BATTERY",
    "CRIMINAL SEXUAL ASSAULT",
    "CRIM SEXUAL ASSAULT",
    "SEX OFFENSE",
    "KIDNAPPING",
    "ROBBERY",
    "STALKING",
    "HUMAN TRAFFICKING",
    "OFFENSE INVOLVING CHILDREN"
]

property_crimes = [
    "THEFT",
    "BURGLARY",
    "MOTOR VEHICLE THEFT",
    "CRIMINAL DAMAGE",
    "ARSON",
    "DECEPTIVE PRACTICE",
    "CRIMINAL TRESPASS"
]

df = df.withColumn(
    "primary_type",
    F.upper(
        F.trim(
            F.coalesce(
                F.col("primary_type"),
                F.lit("UNKNOWN")
            )
        )
    )
)

df = df.withColumn(
    "category",
    F.when(
        F.col("primary_type").isin(persons),
        "persons"
    ).when(
        F.col("primary_type").isin(property_crimes),
        "property"
    ).otherwise("other")
)

#extract year and month
df = df.withColumn(
    "year",
    F.year("incident_date")
).withColumn(
    "month",
    F.month("incident_date")
).cache()


#show category totals
print("\nIncident category totals:")

df.groupBy("category").count().show()


#step 8: calculate monthly incident statistics
group_columns = [
    "community_area",
    "neighbourhood",
    "year",
    "month"
]

monthly = df.groupBy(*group_columns).agg(

    F.count("*").alias("total_incidents"),

    F.sum(
        F.when(
            F.col("category") == "persons", 1
        ).otherwise(0)
    ).alias("persons_incidents"),

    F.sum(
        F.when(
            F.col("category") == "property", 1
        ).otherwise(0)
    ).alias("property_incidents"),

    F.sum(
        F.when(
            F.col("category") == "other", 1
        ).otherwise(0)
    ).alias("other_incidents")
)


#step 9: calculate three most common offences
offences = df.groupBy(
    *group_columns,
    "primary_type"
).count()

ranking = Window.partitionBy(
    *group_columns
).orderBy(
    F.desc("count"),
    F.asc("primary_type")
)

top_offences = offences.withColumn(
    "rank",
    F.row_number().over(ranking)
).filter(
    F.col("rank") <= 3
)

top_three = top_offences.groupBy(
    *group_columns
).agg(
    F.sort_array(
        F.collect_list(
            F.struct(
                "rank",
                "primary_type",
                "count"
            )
        )
    ).alias("ranked_offences")
)

top_three = top_three.withColumn(
    "top_3_offences",
    F.expr("""
        concat_ws(
            '; ',
            transform(
                ranked_offences,
                x -> concat(
                    x.primary_type,
                    ' (',
                    cast(x.count as string),
                    ')'
                )
            )
        )
    """)
).drop("ranked_offences")


#combine monthly totals with common offences
monthly = monthly.join(
    top_three,
    on=group_columns,
    how="left"
).orderBy(
    "community_area",
    "year",
    "month"
)


#step 10: validate results
final_count = df.count()

log(f"\nFinal clean records: {final_count}")

log(
    f"Total removed: "
    f"{original_count - final_count}"
)

log(
    f"Number of neighbourhoods: "
    f"{df.select('community_area').distinct().count()}"
)

dates = df.agg(
    F.min("incident_date").alias("earliest"),
    F.max("incident_date").alias("latest")
).first()

log(f"Earliest date: {dates['earliest']}")
log(f"Latest date: {dates['latest']}")

log(f"Monthly summary rows: {monthly.count()}")

total = monthly.agg(
    F.sum("total_incidents")
).first()[0]

log(f"Sum of monthly incidents: {total}")

assert total == final_count

invalid_totals = monthly.filter(
    F.col("total_incidents") != (
        F.col("persons_incidents")
        + F.col("property_incidents")
        + F.col("other_incidents")
    )
).count()

assert invalid_totals == 0

log("Validation passed")


#document category mapping
log("\nCATEGORY MAPPING")
log("Persons: " + ", ".join(persons))
log("Property: " + ", ".join(property_crimes))
log("Other: all remaining primary offence types")

log("\nSOURCE")
log("Chicago Crimes - 2001 to Present")
log("https://data.cityofchicago.org/resource/ijzp-q8t2.json")
log("Study period: 2022-2024")


#save small aggregated table
monthly_pdf = monthly.toPandas()

monthly_pdf.to_parquet(
    "outputs/neighbourhood_month.parquet",
    index=False
)

with open(
    "outputs/t1_summary.txt",
    "w",
    encoding="utf-8"
) as f:
    f.write("\n".join(summary))

print("\nTask 1 completed!")
print(monthly_pdf.head().to_string(index=False))

spark.stop()