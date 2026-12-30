"""Preview integer conversion and report issues without writing to PostgreSQL."""
from pyspark.sql import functions as F

from db import read_table, start_spark
from number_utils import parse_integer


COLUMNS = ["FTHG", "FTAG", "HS", "AS", "HST", "AST", "HC", "AC"]

spark = start_spark("check football numbers")
try:
    raw = read_table(spark, "raw_results")
    converted = raw.select("league", "Date", "HomeTeam", "AwayTeam", *[
        parse_integer(F.col(c)).alias(c) for c in COLUMNS
    ])
    print("\nConverted columns")
    converted.printSchema()
    converted.show(5, truncate=False)

    checks = []
    for c in COLUMNS:
        missing = F.col(c).isNull() | (F.trim(F.col(c)) == "")
        parsed = parse_integer(F.col(c))
        checks.extend([
            F.count(F.when(missing, 1)).alias(c + "_missing"),
            F.count(F.when(~missing & parsed.isNull(), 1)).alias(c + "_invalid"),
            F.count(F.when(parsed < 0, 1)).alias(c + "_negative"),
        ])
    summary = raw.agg(*checks).first().asDict()
    print("\nColumn     Missing  Invalid  Negative")
    for c in COLUMNS:
        print(f"{c:<10} {summary[c + '_missing']:<8} {summary[c + '_invalid']:<8} {summary[c + '_negative']}")

    suspicious = converted.filter((F.col("HST") > F.col("HS")) | (F.col("AST") > F.col("AS")))
    print("Shots on target greater than shots:", suspicious.count())
    suspicious.show(10, truncate=False)
finally:
    spark.stop()
