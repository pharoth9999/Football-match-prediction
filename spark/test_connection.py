"""Small test: can Spark read raw_results? It only reads and changes nothing."""
from db import read_table, start_spark

spark = start_spark("test connection")
raw = read_table(spark, "raw_results")

raw.groupBy("league").count().orderBy("league").show()
print("Rows in raw_results:", raw.count())

spark.stop()
