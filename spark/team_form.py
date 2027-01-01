"""Calculate team form (Pharoth): matches + fixtures -> team_form.

One row = how well a team was playing just BEFORE a match on as_of_date.
Safe to run every day. It calculates the whole table again each time.
Run clean_matches.py and clean_fixtures.py first.
"""
from pyspark.sql import Window
from pyspark.sql import functions as F

from db import read_table, replace_rows, start_spark
from elo import add_elo


def team_rows(games, side, other):
    """Show each match from one team's side. side is "home" or "away"."""
    return games.select(
        F.col(f"{side}_team_id").alias("team_id"),
        F.col("match_date").alias("as_of_date"),
        F.lit(side).alias("side"),
        "played",
        # 3 points for a win, 1 for a draw, 0 for a loss, empty if not played yet.
        F.when(F.col(f"{side}_goals") > F.col(f"{other}_goals"), 3)
        .when(F.col(f"{side}_goals") == F.col(f"{other}_goals"), 1)
        .when(F.col(f"{side}_goals") < F.col(f"{other}_goals"), 0)
        .alias("points"),
        F.col(f"{side}_goals").alias("goals"),
        F.col(f"{side}_shots").alias("shots"),
        F.col(f"{side}_shots_on_target").alias("shots_on_target"),
        F.col(f"{side}_corners").alias("corners"),
        F.col(f"{side}_elo").alias("elo"),
    )


spark = start_spark("calculate team form")
try:
    # STEP 1: read the matches already played and the upcoming matches.
    matches = read_table(spark, "matches").drop("match_id").withColumn("played", F.lit(True))
    fixtures = read_table(spark, "fixtures").drop("fixture_id").withColumn("played", F.lit(False))
    # An old fixture can already be in matches. Keep only the played one.
    fixtures = fixtures.join(matches, ["match_date", "home_team_id", "away_team_id"], "left_anti")
    # The fixtures have no goals or shots yet, so those columns are empty.
    games = matches.unionByName(fixtures, allowMissingColumns=True)

    # STEP 2: add the Elo score of both teams before each match (see elo.py).
    games = add_elo(spark, games)

    # STEP 3: one match has two teams, so make two rows from each match.
    rows = team_rows(games, "home", "away").unionByName(team_rows(games, "away", "home"))

    # STEP 4: number the played matches of each team: 1, 2, 3...
    # An upcoming match does not add to the count. So "before" is the number of
    # matches the team has played before this date. Same for home and away only.
    earlier = Window.partitionBy("team_id").orderBy("as_of_date").rowsBetween(
        Window.unboundedPreceding, -1
    )

    def count_earlier(condition):
        return F.coalesce(F.sum(F.when(condition, 1).otherwise(0)).over(earlier), F.lit(0))

    is_home = F.col("side") == "home"
    rows = (
        rows.withColumn("before", count_earlier(F.col("played")))
        .withColumn("home_before", count_earlier(F.col("played") & is_home))
        .withColumn("away_before", count_earlier(F.col("played") & ~is_home))
        .cache()
    )

    # STEP 5: the average of the last 5 matches, AFTER each played match.
    # "-4 to 0" means: this match and the 4 matches before it.
    played = rows.filter("played")
    last_5 = Window.partitionBy("team_id").orderBy("as_of_date").rowsBetween(-4, 0)
    last_5_side = Window.partitionBy("team_id", "side").orderBy("as_of_date").rowsBetween(-4, 0)

    all_form = played.select(
        "team_id",
        (F.col("before") + 1).alias("before"),
        *[
            F.avg(column).over(last_5).alias(f"avg_{column}_5")
            for column in ["points", "goals", "shots", "shots_on_target", "corners"]
        ],
    )

    def side_form(side):
        return played.filter(F.col("side") == side).select(
            "team_id",
            (F.col(f"{side}_before") + 1).alias(f"{side}_before"),
            F.avg("points").over(last_5_side).alias(f"{side}_points_5"),
        )

    # STEP 6: a team that has played 12 matches gets its form after match 12.
    # So a match never uses its own goals or shots. We do not know them before it.
    form = (
        rows.join(all_form, ["team_id", "before"], "left")
        .join(side_form("home"), ["team_id", "home_before"], "left")
        .join(side_form("away"), ["team_id", "away_before"], "left")
        .select(
            "team_id", "as_of_date",
            "avg_points_5", "avg_goals_5", "avg_shots_5",
            "avg_shots_on_target_5", "avg_corners_5",
            "home_points_5", "away_points_5", "elo",
        )
        .cache()
    )

    # STEP 7: check the rows, then save them.
    if form.isEmpty():
        raise ValueError("No matches found. Run clean_matches.py first. Nothing was saved.")
    repeated = form.groupBy("team_id", "as_of_date").count().filter(F.col("count") > 1)
    if not repeated.isEmpty():
        repeated.show(20)
        raise ValueError("A team has two matches on one date. Nothing was saved.")
    replace_rows(spark, form, "team_form")

    print("\nRows in team_form:")
    teams = read_table(spark, "teams").select("team_id", "league", "team_name")
    saved = read_table(spark, "team_form").join(teams, "team_id").cache()
    saved.groupBy("league").agg(
        F.count("*").alias("rows"),
        F.countDistinct("team_id").alias("teams"),
        F.max("as_of_date").alias("last_date"),
    ).orderBy("league").show()
finally:
    spark.stop()
