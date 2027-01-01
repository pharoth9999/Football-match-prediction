"""Clean the match data (Alex): raw_results -> teams and matches.

Safe to run every day. It adds only new teams and new matches, so the ids
stay the same. It does not update a match that is already in the table.
"""
from pyspark.sql import functions as F

from db import add_rows, read_table, start_spark
from date_utils import parse_match_date
from number_utils import parse_integer
from duplicate_utils import KEYS, keep_latest_results, with_match_keys
from team_names import EUROPEAN, read_team_map, use_our_names

spark = start_spark("clean matches")

# STEP 1: read the raw data. Every column from the file is text.
raw = read_table(spark, "raw_results")
raw = use_our_names(spark, raw, "HomeTeam", "AwayTeam")

# STEP 2: validate match keys and keep the latest row for each match.
keyed = with_match_keys(raw, "Date", "HomeTeam", "AwayTeam")
bad_key = F.lit(False)
for column in KEYS:
    bad_key = bad_key | F.col(column).isNull() | (F.trim(F.col(column).cast("string")) == "")
if keyed.filter(bad_key).limit(1).count():
    raise ValueError("Incomplete match keys in raw_results. Run check_duplicates.py first.")
raw = keep_latest_results(raw)


# STEP 3: change text to dates and numbers, and use our column names.
def number(column):
    # Missing text becomes null. Reject malformed values before writing below.
    return parse_integer(F.col(column))


numeric_columns = ["FTHG", "FTAG", "HS", "AS", "HST", "AST", "HC", "AC"]
invalid = F.lit(False)
for column in numeric_columns:
    value = F.trim(F.col(column))
    invalid = invalid | (
        value.isNotNull() & (value != "") &
        (number(column).isNull() | (number(column) < 0))
    )
if raw.filter(invalid).limit(1).count():
    raise ValueError("Invalid or negative numbers in raw_results. Run check_numbers.py first.")


clean = raw.select(
    "league",
    "season",
    parse_match_date(F.col("Date")).alias("match_date"),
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
# A club such as Arsenal is already there from its own league. A club from another
# country, such as Benfica, has no league in our data, so its league is "other".
home_league = all_teams.filter(~F.col("league").isin(EUROPEAN))
others = (
    all_teams.filter(F.col("league").isin(EUROPEAN))
    .select(F.lit("other").alias("league"), "team_name").distinct()
    .join(home_league, "team_name", "left_anti")
)
all_teams = home_league.unionByName(others)
new_teams = all_teams.join(read_table(spark, "teams"), "team_name", "left_anti")
team_map = read_team_map(spark)
new_teams = new_teams.join(team_map, ["league", "team_name"], "left")
add_rows(new_teams.select("league", "team_name", "fixture_name").coalesce(1), "teams")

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

# Run clean_fixtures.py to map and save upcoming fixtures.

spark.stop()
