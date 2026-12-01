from pyspark.sql import SparkSession

#create spark session
spark = SparkSession.builder \
    .appName("SafeStay") \
    .master("local[2]") \
    .getOrCreate()

spark.sparkContext.setLogLevel("ERROR")

#test spark
spark.range(5).show()

spark.stop()