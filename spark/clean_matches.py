"""Clean the match data (Alex): raw_results -> teams and matches.

Safe to run every day. It adds only new teams and new matches, so the ids
stay the same. It does not update a match that is already in the table.
"""
from pyspark.sql import Window
from pyspark.sql import functions as F

from db import add_rows, read_table, start_spark

spark = start_spark("clean matches")

# STEP 1: read the raw data. Every column from the file is text.
raw = read_table(spark, "raw_results")

# STEP 2: keep one row for each match. If there are two, keep the newest.
same_match = Window.partitionBy("league", "Date", "HomeTeam", "AwayTeam")
newest_first = same_match.orderBy(F.col("loaded_at").desc())
raw = (
    raw.withColumn("row_number", F.row_number().over(newest_first))
    .filter("row_number = 1")
)


# STEP 3: change text to dates and numbers, and use our column names.
def number(column):
    # Empty text becomes an empty value (null). Other text stops the job with
    # an error, so we notice bad data.
    return F.nullif(F.col(column), F.lit("")).cast("int")


clean = raw.select(
    "league",
    "season",
    F.to_date("Date", "yyyy-MM-dd").alias("match_date"),
    F.trim("HomeTeam").alias("home_team"),
    F.trim("AwayTeam").alias("away_team"),
    number("FTHG").alias("home_goals"),
    number("FTAG").alias("away_goals"),
    F.col("FTR").alias("result"),
    number("HS").alias("home_shots"),
    number("AS").alias("away_shots"),
    number("HST").alias("home_shots_on_target"),
    number("AST").alias("away_shots_on_target"),
    number("HC").alias("home_corners"),
    number("AC").alias("away_corners"),
).cache()

# STEP 4: add teams that are not in the teams table yet.
# PostgreSQL gives each new team its team_id. "left_anti" means: keep only the
# rows that have no partner in the other table.
all_teams = (
    clean.select("league", F.col("home_team").alias("team_name"))
    .union(clean.select("league", "away_team"))
    .distinct()
)
new_teams = all_teams.join(read_table(spark, "teams"), "team_name", "left_anti")
add_rows(new_teams.select("league", "team_name").coalesce(1), "teams")

# STEP 5: use team_id in place of the team names.
# We read teams again, because now it also has the new teams.
teams = read_table(spark, "teams").select("team_id", "team_name")
home = teams.toDF("home_team_id", "home_team")
away = teams.toDF("away_team_id", "away_team")
matches = (
    clean.join(home, "home_team").join(away, "away_team")
    .drop("home_team", "away_team")
)

# STEP 6: add matches that are not in the matches table yet.
match_key = ["match_date", "home_team_id", "away_team_id"]
new_matches = matches.join(read_table(spark, "matches"), match_key, "left_anti")
add_rows(new_matches.coalesce(4), "matches")

print("Matches in raw_results:", clean.count())
print("Teams in the table:    ", read_table(spark, "teams").count())
print("Matches in the table:  ", read_table(spark, "matches").count())

# TODO (Alex, next card): fill teams.fixture_name from a CSV file, then fill
# the fixtures table from raw_fixtures.

spark.stop()
