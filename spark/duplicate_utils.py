"""Build comparable match keys and keep the latest results row per key."""
from pyspark.sql import Window
from pyspark.sql import functions as F

from date_utils import parse_match_date


KEYS = ["_league_key", "_date_key", "_home_key", "_away_key"]


def with_match_keys(df, date_column, home_column, away_column):
    return (
        df.withColumn("_league_key", F.trim(F.col("league")))
        .withColumn("_date_key", parse_match_date(F.col(date_column)))
        .withColumn("_home_key", F.trim(F.col(home_column)))
        .withColumn("_away_key", F.trim(F.col(away_column)))
    )


def keep_latest_results(df):
    keyed = with_match_keys(df, "Date", "HomeTeam", "AwayTeam")
    # Break timestamp ties consistently using the source values.
    fields = [F.col(c) for c in sorted(df.columns) if c != "loaded_at"]
    tie_breaker = F.sha2(F.to_json(F.struct(*fields)), 256)
    order = Window.partitionBy(*KEYS).orderBy(
        F.col("loaded_at").desc_nulls_last(),
        # The same match can be there with and without shots. Keep the one with shots.
        (F.coalesce(F.trim(F.col("HS")), F.lit("")) != "").desc(),
        tie_breaker.desc(),
    )
    return (
        keyed.withColumn("_row_number", F.row_number().over(order))
        .filter(F.col("_row_number") == 1)
        .drop("_row_number", *KEYS)
    )
