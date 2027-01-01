"""Clean upcoming fixtures: raw_fixtures -> fixtures.

Safe to run every day. It adds new fixtures. If a match moved to a new date,
it changes the date and keeps the same fixture_id.
"""
from pyspark.sql import functions as F

from date_utils import parse_match_date
from db import add_rows, read_table, start_spark, update_fixture_dates
from team_names import EUROPEAN, read_team_map, use_our_names


# In one season, a team plays each opponent at home only once. So these columns
# find the same match again, even when its date changes. In Europe two teams can meet
# again in the knockout rounds, so we compare only with matches not played yet.
MATCH = ["league", "season_start", "home_team_id", "away_team_id"]


def season_start(column):
    """Return the year the season starts in. A season runs from July to June."""
    return F.when(F.month(column) >= 7, F.year(column)).otherwise(F.year(column) - 1)


def stop_if_repeated(df, message):
    """Stop when a match is there twice, because we cannot know the right date."""
    repeated = df.groupBy(*MATCH).count().filter(F.col("count") > 1)
    if repeated.count():
        repeated.show(20, truncate=False)
        raise ValueError(message + " No fixtures were saved.")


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
    # In the European competitions every club can play, and the name is already ours.
    lookup = lookup.unionByName(teams.select(
        F.explode(F.array(*[F.lit(name) for name in EUROPEAN])).alias("league"),
        "team_name", F.col("team_name").alias("fixture_name"), "team_id",
    ))
    home = lookup.select(
        "league", F.col("fixture_name").alias("home_name"),
        F.col("team_id").alias("home_team_id"),
    )
    away = lookup.select(
        "league", F.col("fixture_name").alias("away_name"),
        F.col("team_id").alias("away_team_id"),
    )

    raw = read_table(spark, "raw_fixtures")
    prepared = use_our_names(spark, raw, "team1", "team2").select(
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

    played_key = ["match_date", "home_team_id", "away_team_id"]
    played = read_table(spark, "matches").select(*played_key)
    columns = ["league", "match_date", "home_team_id", "away_team_id"]
    clean = (
        resolved.select(*columns).distinct()
        .join(played, played_key, "left_anti")
        .withColumn("season_start", season_start(F.col("match_date")))
    )
    existing = (
        read_table(spark, "fixtures").join(played, played_key, "left_anti")
        .withColumn("season_start", season_start(F.col("match_date")))
        .withColumnRenamed("match_date", "saved_date")
        .select("fixture_id", "saved_date", *MATCH)
    )
    stop_if_repeated(clean, "raw_fixtures has two dates for the same match.")
    stop_if_repeated(existing, "The fixtures table has the same match twice.")

    # Compare with the saved fixtures: no fixture_id means the match is new.
    compared = clean.join(existing, MATCH, "left").cache()
    new = compared.filter(F.col("fixture_id").isNull()).select(*columns)
    new_count = new.count()
    moved = (
        compared.filter(F.col("saved_date") != F.col("match_date"))
        .select("fixture_id", "league", "saved_date", "match_date")
        .orderBy("fixture_id").collect()
    )
    print("Raw fixtures:", raw.count())
    print("Upcoming rows before deduplication:", resolved.count())
    print("Unique upcoming fixtures:", clean.count())
    print("Fixtures with a new date:", len(moved))
    for row in moved:
        print(f"  fixture_id {row.fixture_id} ({row.league}): {row.saved_date} -> {row.match_date}")
    print("New fixtures to save:", new_count)
    if moved:
        update_fixture_dates(spark, [(row.fixture_id, row.match_date) for row in moved])
    if new_count:
        add_rows(new.coalesce(1), "fixtures")
    print("Fixtures saved:", read_table(spark, "fixtures").count())
finally:
    spark.stop()
