"""Preview date conversion without changing PostgreSQL."""
from pyspark.sql import functions as F

from date_utils import parse_match_date
from db import read_table, start_spark


spark = start_spark("check football dates")
try:
    for table, column in [("raw_results", "Date"), ("raw_fixtures", "date")]:
        raw = read_table(spark, table)
        dates = raw.select("league", F.col(column).alias("raw_date"))
        dates = dates.withColumn("match_date", parse_match_date(F.col("raw_date")))
        print(f"\n{table}: date preview")
        dates.show(5, truncate=False)
        dates.printSchema()
        print("Unparsed dates:", dates.filter(F.col("match_date").isNull()).count())
        dates.filter(F.col("match_date").isNull()).show(10, truncate=False)

    print("\nDate format examples")
    examples = spark.createDataFrame([("2026-08-21",), ("8/28/2026",), ("invalid",)], ["raw_date"])
    examples.withColumn("match_date", parse_match_date(F.col("raw_date"))).show()
finally:
    spark.stop()
