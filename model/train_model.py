"""Train and test the model (Pharoth): team_form -> model_results and predictions.

The model gives the chance of a home win (H), a draw (D) and an away win (A).
Two small extra models predict the goals of both teams (see predict_score.py).
Safe to run every day. It adds one new test result and replaces all predictions.
Run clean_matches.py, clean_fixtures.py and team_form.py first.
"""
import os

import pandas as pd
import psycopg
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from predict_score import predict_scores, test_scores, train_goal_models

MODEL_NAME = "logistic_regression"
TEST_START = "2025-08-01"  # train on matches before this date, test on the others

# The numbers from team_form. The model gets them for the home and the away team.
FORM = [
    "avg_points_5", "avg_goals_5", "avg_shots_5", "avg_shots_on_target_5",
    "avg_corners_5", "home_points_5", "away_points_5", "elo",
]
FEATURES = [f"home_{name}" for name in FORM] + [f"away_{name}" for name in FORM]

# team_form holds the form BEFORE each match, so the model never sees
# the goals or shots of the match it must predict.
FORM_COLUMNS = ", ".join(
    f"{side}.{name} AS {prefix}_{name}"
    for side, prefix in [("h", "home"), ("a", "away")]
    for name in FORM
)
FORM_JOINS = """
    LEFT JOIN team_form h ON h.team_id = g.home_team_id AND h.as_of_date = g.match_date
    LEFT JOIN team_form a ON a.team_id = g.away_team_id AND a.as_of_date = g.match_date
"""

PLAYED_MATCHES = f"""
    SELECT g.league, g.match_date, g.result, g.home_goals, g.away_goals, {FORM_COLUMNS}
    FROM matches g {FORM_JOINS}
    ORDER BY g.match_date, g.match_id
"""

# Skip a fixture when its result is already in matches.
UPCOMING_MATCHES = f"""
    SELECT g.fixture_id, g.league, {FORM_COLUMNS}
    FROM fixtures g {FORM_JOINS}
    WHERE g.match_date >= CURRENT_DATE
      AND NOT EXISTS (
          SELECT 1 FROM matches m
          WHERE m.match_date = g.match_date
            AND m.home_team_id = g.home_team_id
            AND m.away_team_id = g.away_team_id
      )
    ORDER BY g.match_date, g.fixture_id
"""


def connect():
    # Inside Docker the database host is "postgres" and the port is 5432.
    return psycopg.connect(
        host="postgres",
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )


def read_rows(connection, sql):
    """Read rows and stop if a match has no form."""
    cursor = connection.execute(sql)
    rows = pd.DataFrame(cursor.fetchall(), columns=[column.name for column in cursor.description])
    # Every team has an Elo, so an empty Elo means that the team_form row is missing.
    missing = rows["home_elo"].isna() | rows["away_elo"].isna()
    if missing.any():
        raise ValueError(f"{missing.sum()} matches have no team form. "
                         "Run team_form.py first. Nothing was saved.")
    return rows


def check_score_columns(connection):
    """Stop early if the database was made before we had the score columns."""
    try:
        connection.execute("SELECT expected_home_goals, expected_away_goals, likely_score "
                           "FROM predictions LIMIT 0")
    except psycopg.errors.UndefinedColumn:
        raise ValueError("The predictions table has no score columns. "
                         "Run sql/create_tables.sql first. Nothing was saved.") from None


def new_model():
    return make_pipeline(
        # A new team has no last 5 matches yet. Use the middle value of all teams.
        SimpleImputer(strategy="median"),
        # Elo is about 1500 and points are 0 to 3. Put all numbers on the same scale.
        StandardScaler(),
        LogisticRegression(max_iter=1000),
    )


def main():
    # STEP 1: read the matches already played and the upcoming matches.
    with connect() as connection:
        check_score_columns(connection)
        played = read_rows(connection, PLAYED_MATCHES)
        upcoming = read_rows(connection, UPCOMING_MATCHES)

    # STEP 2: split by date. The model learns from the past and is tested on newer matches.
    is_test = pd.to_datetime(played["match_date"]) >= TEST_START
    train, test = played[~is_test], played[is_test]
    if train.empty or test.empty:
        raise ValueError("Not enough matches. Run clean_matches.py first. Nothing was saved.")

    # STEP 3: train on the older matches, then test on matches the model has not seen.
    model = new_model().fit(train[FEATURES], train["result"])
    guesses = model.predict(test[FEATURES])
    accuracy = float(accuracy_score(test["result"], guesses))
    # The simple guess: always say "home win".
    baseline = float((test["result"] == "H").mean())

    print("Matches to train:", len(train))
    print("Matches to test: ", len(test))
    print(f"Model is right:        {accuracy:.1%}")
    print(f"Always 'home win':     {baseline:.1%}")
    print("\nThe same test for each league:")
    right = (test["result"] == guesses).groupby(test["league"])
    home_wins = (test["result"] == "H").groupby(test["league"])
    print(pd.DataFrame({
        "matches": right.size(), "model": right.mean(), "always home": home_wins.mean(),
    }).round(3).to_string())
    print("\nTest matches: real result (rows) and model's guess (columns)")
    print(pd.crosstab(test["result"], guesses).reindex(
        index=["H", "D", "A"], columns=["H", "D", "A"], fill_value=0
    ).rename_axis(index="real", columns="guess"))

    test_scores(train, test, FEATURES)

    # STEP 4: the test is finished, so train again with ALL played matches.
    # Then the models also know the newest matches when they predict the future.
    model = new_model().fit(played[FEATURES], played["result"])
    goal_models = train_goal_models(played, FEATURES)

    # STEP 5: get the three chances for each upcoming match. They add up to 1.
    # Also get the expected goals and the most likely score.
    predictions = []
    if not upcoming.empty:
        chances = pd.DataFrame(model.predict_proba(upcoming[FEATURES]), columns=model.classes_)
        upcoming["predicted_result"] = chances.idxmax(axis=1)  # the biggest chance
        scores = predict_scores(goal_models, upcoming, FEATURES)
        predictions = [
            (int(fixture_id), float(home), float(draw), float(away), result,
             home_goals, away_goals, top_3[0])
            for fixture_id, home, draw, away, result, (home_goals, away_goals, top_3) in zip(
                upcoming["fixture_id"], chances["H"], chances["D"], chances["A"],
                upcoming["predicted_result"], scores,
            )
        ]

    # STEP 6: save everything in one step. If there is an error, the old rows are still there.
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO model_results (model_name, accuracy, baseline_accuracy, test_matches) "
            "VALUES (%s, %s, %s, %s)",
            (MODEL_NAME, accuracy, baseline, len(test)),
        )
        cursor.execute("DELETE FROM predictions")
        cursor.executemany(
            "INSERT INTO predictions (fixture_id, prob_home, prob_draw, prob_away, predicted_result, "
            "expected_home_goals, expected_away_goals, likely_score) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            predictions,
        )

    print("\nPredictions saved:", len(predictions))
    if predictions:
        print(upcoming.groupby("league")["predicted_result"].value_counts()
              .unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
