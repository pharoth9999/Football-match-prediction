"""Check duplicate match keys without writing to PostgreSQL."""
from pyspark.sql import functions as F

from db import read_table, start_spark
from duplicate_utils import KEYS, with_match_keys


spark = start_spark("check duplicate football matches")
try:
    for table, date_col, home_col, away_col in [
        ("raw_results", "Date", "HomeTeam", "AwayTeam"),
        ("raw_fixtures", "date", "team1", "team2"),
    ]:
        raw = read_table(spark, table)
        keyed = with_match_keys(raw, date_col, home_col, away_col)
        bad_key = F.lit(False)
        for c in KEYS:
            bad_key = bad_key | F.col(c).isNull() | (F.trim(F.col(c).cast("string")) == "")
        invalid = keyed.filter(bad_key)
        valid = keyed.filter(~bad_key)
        groups = valid.groupBy(*KEYS).count().filter(F.col("count") > 1)
        totals = groups.agg(
            F.count("*").alias("groups"),
            F.coalesce(F.sum(F.col("count") - 1), F.lit(0)).alias("extra"),
        ).first()
        print(f"\n{table}")
        print("Total rows:", raw.count())
        print("Rows with incomplete keys:", invalid.count())
        print("Duplicate groups:", totals["groups"])
        print("Extra rows in duplicate groups:", totals["extra"])
        groups.show(10, truncate=False)
finally:
    spark.stop()
