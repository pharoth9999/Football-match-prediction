"""Shared helpers: start Spark, read a table and add rows to a table."""
import os

from pyspark.sql import SparkSession

# Inside Docker the database host is "postgres" and the port is 5432.
URL = f"jdbc:postgresql://postgres:5432/{os.environ['POSTGRES_DB']}"
OPTIONS = {
    "user": os.environ["POSTGRES_USER"],
    "password": os.environ["POSTGRES_PASSWORD"],
    "driver": "org.postgresql.Driver",
}


def start_spark(name):
    spark = SparkSession.builder.appName(name).getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def read_table(spark, table):
    return spark.read.jdbc(URL, table, properties=OPTIONS)


def add_rows(df, table):
    """Add rows and keep the old ones. Never use mode "overwrite" here:
    it would delete the table and its ids."""
    df.write.jdbc(URL, table, mode="append", properties=OPTIONS)


def replace_rows(spark, df, table):
    """Replace all rows of a table that we calculate again each time, like team_form.
    Never use it for teams, matches or fixtures, because their ids would change.
    Spark saves to a helper table first. Then PostgreSQL changes the rows in one
    step, so if there is an error, the old rows are still there."""
    helper = table + "_new"
    df.coalesce(4).write.jdbc(URL, helper, mode="overwrite", properties=OPTIONS)
    columns = ", ".join(df.columns)
    connection = spark._jvm.java.sql.DriverManager.getConnection(
        URL, OPTIONS["user"], OPTIONS["password"]
    )
    try:
        connection.setAutoCommit(False)
        statement = connection.createStatement()
        statement.executeUpdate(f"DELETE FROM {table}")
        statement.executeUpdate(f"INSERT INTO {table} ({columns}) SELECT {columns} FROM {helper}")
        statement.executeUpdate(f"DROP TABLE {helper}")
        connection.commit()
    finally:
        # Closing without a commit cancels the changes.
        connection.close()


def update_fixture_dates(spark, changes):
    """Change match_date for each (fixture_id, new_date). The ids stay the same.
    Spark can only add rows, so this sends UPDATE commands to PostgreSQL.
    It saves all changes or, if there is an error, none of them."""
    connection = spark._jvm.java.sql.DriverManager.getConnection(
        URL, OPTIONS["user"], OPTIONS["password"]
    )
    try:
        connection.setAutoCommit(False)
        update = connection.prepareStatement(
            "UPDATE fixtures SET match_date = CAST(? AS date) WHERE fixture_id = ?"
        )
        for fixture_id, new_date in changes:
            update.setString(1, new_date.isoformat())
            update.setInt(2, fixture_id)
            if update.executeUpdate() != 1:
                raise ValueError(f"fixture_id {fixture_id} was not found. No dates were changed.")
        connection.commit()
    finally:
        # Closing without a commit cancels the changes.
        connection.close()
