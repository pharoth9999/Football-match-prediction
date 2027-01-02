"""Load the reviewed team names, so each club has one name in our tables."""
from pathlib import Path

from pyspark.sql import functions as F

# These two have clubs from many countries. Each one has its own results and fixtures,
# but a club like Arsenal keeps the team_id it already has from the Premier League.
EUROPEAN = ["champions-league", "europa-league"]


def read_names(spark, file, columns):
    path = str(Path(__file__).with_name(file))
    names = spark.read.option("header", True).csv(path)
    return names.select(*[F.trim(F.col(c)).alias(c) for c in columns])


def read_team_map(spark):
    """Names of the 5 leagues: fixture name -> results name."""
    return read_names(spark, "team_name_map.csv", ["league", "team_name", "fixture_name"])


def use_our_names(spark, df, home, away):
    """Change the club names of the two European competitions to our team_name.

    The sources write one club in many ways, such as "Man Utd" and "Manchester
    United FC". The 5 leagues stay as they are. A match with an unknown name is
    printed and left out, so a new spelling does not stop the whole pipeline.
    """
    names = read_names(spark, "europe_team_names.csv", ["source_name", "team_name"])
    is_european = F.col("league").isin(EUROPEAN)
    for column in [home, away]:
        df = df.join(names, F.trim(F.col(column)) == F.col("source_name"), "left")
        df = df.withColumn("our_" + column, F.when(is_european, F.col("team_name"))
                           .otherwise(F.col(column))).drop("source_name", "team_name")
    df = df.cache()

    unknown = is_european & (F.col("our_" + home).isNull() | F.col("our_" + away).isNull())
    left_out = df.filter(unknown).select("league", home, away)
    if not left_out.isEmpty():
        print("LEFT OUT: add these names to europe_team_names.csv")
        left_out.show(50, truncate=False)
    return (
        df.filter(~unknown).drop(home, away)
        .withColumnRenamed("our_" + home, home).withColumnRenamed("our_" + away, away)
    )
