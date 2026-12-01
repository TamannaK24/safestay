import os
from pathlib import Path

#fix spark hostname issue
os.environ["SPARK_LOCAL_HOSTNAME"] = "localhost"
os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

#create spark session
spark = (
    SparkSession.builder
    .appName("SafeStayVerification")
    .master("local[2]")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.driver.bindAddress", "127.0.0.1")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

#get individual parquet files
files = sorted(
    Path("data/raw_incidents_weekly").glob("*.parquet")
)

paths = [file.resolve().as_posix() for file in files]

print("Parquet files found:", len(paths))

if not paths:
    raise FileNotFoundError("No parquet files found")

#read individual parquet files
df = spark.read.parquet(*paths)

#check total records
print("Total records:", df.count())

#display schema
df.printSchema()

#show sample records
df.show(5, truncate=False)

#check date range
df.select(
    F.min("date").alias("earliest_date"),
    F.max("date").alias("latest_date")
).show(truncate=False)

#count incidents per year
df.groupBy(
    F.substring("date", 1, 4).alias("year")
).count().orderBy("year").show()

#check unique incident ids
print("Unique incident IDs:", df.select("id").distinct().count())

spark.stop()