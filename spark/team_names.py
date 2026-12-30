"""Load the reviewed mapping from fixture names to results team names."""
from pathlib import Path

from pyspark.sql import functions as F


def read_team_map(spark):
    path = str(Path(__file__).with_name("team_name_map.csv"))
    mapping = spark.read.option("header", True).csv(path)
    return mapping.select(*[
        F.trim(F.col(c)).alias(c) for c in ["league", "team_name", "fixture_name"]
    ])
