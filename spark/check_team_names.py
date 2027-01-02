"""Check fixture-name mappings and preview team IDs without writing data."""
from pyspark.sql import functions as F

from db import read_table, start_spark
from team_names import EUROPEAN, read_team_map


spark = start_spark("check football team names")
try:
    mapping = read_team_map(spark)
    for keys in [["league", "fixture_name"], ["league", "team_name"]]:
        duplicate = mapping.groupBy(*keys).count().filter(F.col("count") > 1)
        if duplicate.count():
            duplicate.show(truncate=False)
            raise ValueError(f"Duplicate entries in team mapping: {keys}")
    incomplete = F.lit(False)
    for c in ["league", "team_name", "fixture_name"]:
        incomplete = incomplete | F.col(c).isNull() | (F.col(c) == "")
    if mapping.filter(incomplete).count():
        raise ValueError("The team mapping has empty fields.")

    # The European competitions use europe_team_names.csv. clean_matches.py and
    # clean_fixtures.py print their unknown names.
    fixtures = read_table(spark, "raw_fixtures").filter(~F.col("league").isin(EUROPEAN))
    fixture_names = (
        fixtures.select("league", F.trim("team1").alias("fixture_name"))
        .union(fixtures.select("league", F.trim("team2").alias("fixture_name")))
        .distinct()
    )
    resolved = fixture_names.join(mapping, ["league", "fixture_name"], "left")
    missing = resolved.filter(F.col("team_name").isNull())
    print("Distinct fixture names:", fixture_names.count())
    print("Unmapped fixture names:", missing.count())
    missing.show(100, truncate=False)

    results = read_table(spark, "raw_results")
    result_names = (
        results.select("league", F.trim("HomeTeam").alias("team_name"))
        .union(results.select("league", F.trim("AwayTeam").alias("team_name")))
        .distinct()
    )
    absent = mapping.join(result_names, ["league", "team_name"], "left_anti")
    print("Mappings without a matching results name:", absent.count())
    absent.show(100, truncate=False)

    teams = read_table(spark, "teams").select("league", "team_name", "team_id")
    preview = resolved.join(teams, ["league", "team_name"], "left")
    print("Fixture names awaiting a team ID:", preview.filter(F.col("team_id").isNull()).count())
    preview.orderBy("league", "fixture_name").show(10, truncate=False)
finally:
    spark.stop()
