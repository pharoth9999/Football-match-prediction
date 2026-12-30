"""Preview the raw PostgreSQL tables with PySpark. This makes no changes."""
from db import read_table, start_spark


spark = start_spark("preview raw football data")

try:
    # Read historical results and upcoming fixtures from PostgreSQL.
    raw_results = read_table(spark, "raw_results")
    raw_fixtures = read_table(spark, "raw_fixtures")

    print("\nHistorical results")
    raw_results.printSchema()
    raw_results.show(5, truncate=False)
    print("Rows:", raw_results.count())

    print("\nUpcoming fixtures")
    raw_fixtures.printSchema()
    raw_fixtures.show(5, truncate=False)
    print("Rows:", raw_fixtures.count())
finally:
    spark.stop()
