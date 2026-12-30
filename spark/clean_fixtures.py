"""Clean upcoming fixtures and append new rows to PostgreSQL."""
from pyspark.sql import functions as F

from date_utils import parse_match_date
from db import add_rows, read_table, start_spark
from team_names import read_team_map


spark = start_spark("clean upcoming fixtures")
try:
    mapping = read_team_map(spark)
    duplicate_names = (
        mapping.groupBy("league", "fixture_name")
        .count().filter(F.col("count") > 1)
    )
    if duplicate_names.count():
        duplicate_names.show(20, truncate=False)
        raise ValueError("Duplicate fixture names in team_name_map.csv.")

    teams = read_table(spark, "teams").select("league", "team_name", "team_id")
    lookup = mapping.join(teams, ["league", "team_name"], "left")
    home = lookup.select(
        "league", F.col("fixture_name").alias("home_name"),
        F.col("team_id").alias("home_team_id"),
    )
    away = lookup.select(
        "league", F.col("fixture_name").alias("away_name"),
        F.col("team_id").alias("away_team_id"),
    )

    raw = read_table(spark, "raw_fixtures")
    prepared = raw.select(
        F.trim("league").alias("league"),
        parse_match_date(F.col("date")).alias("match_date"),
        F.trim("team1").alias("home_name"),
        F.trim("team2").alias("away_name"),
    )
    invalid_dates = prepared.filter(F.col("match_date").isNull())
    if invalid_dates.count():
        invalid_dates.show(20, truncate=False)
        raise ValueError("Invalid fixture dates. No fixtures were saved.")

    # Include today because some source fixtures do not have a time.
    upcoming = prepared.filter(F.col("match_date") >= F.current_date())
    resolved = (
        upcoming.join(home, ["league", "home_name"], "left")
        .join(away, ["league", "away_name"], "left")
        .cache()
    )
    invalid = resolved.filter(
        F.col("home_team_id").isNull() | F.col("away_team_id").isNull()
        | (F.col("home_team_id") == F.col("away_team_id"))
    )
    if invalid.count():
        invalid.show(20, truncate=False)
        raise ValueError("Unresolved or identical teams. Check the mapping and teams table. No fixtures were saved.")

    columns = ["league", "match_date", "home_team_id", "away_team_id"]
    key = ["match_date", "home_team_id", "away_team_id"]
    clean = resolved.select(*columns).distinct()
    existing = read_table(spark, "fixtures").select(*key)
    new = clean.join(existing, key, "left_anti")
    new_count = new.count()
    print("Raw fixtures:", raw.count())
    print("Upcoming rows before deduplication:", resolved.count())
    print("Unique upcoming fixtures:", clean.count())
    print("New fixtures to save:", new_count)
    if new_count:
        add_rows(new.coalesce(1), "fixtures")
    print("Fixtures saved:", read_table(spark, "fixtures").count())
finally:
    spark.stop()
