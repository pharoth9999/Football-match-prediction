"""Test: do cards, fouls and half-time score make the model better?

It only reads raw_results. It saves nothing, so the real predictions stay the same.
Each test trains on the matches before 1 August and predicts the season after it.
Run it from the project folder:
  docker compose run --rm -v ./spark:/spark:ro model test_extra_stats.py
"""
import sys

import numpy as np
import pandas as pd

from train_model import TEST_START, connect, new_model

sys.path.insert(0, "/spark")  # the same Elo and team names as the pipeline
from elo import START, elo_change  # noqa: E402

EUROPEAN = ["champions-league", "europa-league"]
FIRST_TEST_YEAR = 2016  # so the first test still has 6 seasons to learn from

NOW = ["points", "goals", "shots", "shots_on_target", "corners",
       "home_points", "away_points", "elo"]
CARDS = ["yellow", "red"]
FOULS = ["fouls"]
HALF_TIME = ["half_time_goals", "half_time_conceded"]
MODELS = {
    "model now": NOW,
    "+ cards": NOW + CARDS,
    "+ fouls": NOW + FOULS,
    "+ half-time": NOW + HALF_TIME,
    "+ all three": NOW + CARDS + FOULS + HALF_TIME,
}


def read_matches():
    """Read raw_results and clean it the same way as clean_matches.py."""
    with connect() as connection:
        cursor = connection.execute("SELECT * FROM raw_results")
        games = pd.DataFrame(cursor.fetchall(), columns=[c.name for c in cursor.description])
    names = pd.read_csv("/spark/europe_team_names.csv", dtype=str)
    names = dict(zip(names["source_name"].str.strip(), names["team_name"].str.strip()))
    european = games["league"].isin(EUROPEAN)
    for column in ["HomeTeam", "AwayTeam"]:
        team = games[column].str.strip()
        games[column] = team.where(~european, team.map(names))
    for column in ["FTHG", "FTAG", "HTHG", "HTAG", "HS", "AS", "HST", "AST",
                   "HF", "AF", "HC", "AC", "HY", "AY", "HR", "AR"]:
        games[column] = pd.to_numeric(games[column], errors="coerce")
    games["date"] = pd.to_datetime(games["Date"].str.strip(), format="mixed")
    key = ["date", "HomeTeam", "AwayTeam"]
    # The same match can be there two times. Keep the newest, then the one with shots.
    games["no_shots"] = games["HS"].isna()
    return (
        games.dropna(subset=key)
        .sort_values(key + ["loaded_at", "no_shots"], ascending=[True, True, True, False, True])
        .drop_duplicates(key).reset_index(drop=True)
    )


def add_form(games):
    """Add the form of both teams BEFORE each match: the average of their last 5 matches."""
    elo, home_elo, away_elo = {}, [], []
    for home, away, home_goals, away_goals in zip(
        games["HomeTeam"], games["AwayTeam"], games["FTHG"], games["FTAG"]
    ):
        home_now, away_now = elo.get(home, START), elo.get(away, START)
        home_elo.append(home_now)
        away_elo.append(away_now)
        change = elo_change(home_now, away_now, home_goals, away_goals)
        elo[home], elo[away] = home_now + change, away_now - change

    def team_rows(side, us, them, team_elo):
        goals, conceded = games[f"FT{us}G"], games[f"FT{them}G"]
        points = np.select([goals > conceded, goals == conceded], [3.0, 1.0], 0.0)
        return pd.DataFrame({
            "match": games.index, "side": side, "date": games["date"],
            "team": games["HomeTeam" if side == "home" else "AwayTeam"],
            "elo": team_elo, "points": points, "goals": goals,
            "home_points": points if side == "home" else np.nan,
            "away_points": points if side == "away" else np.nan,
            "shots": games[f"{us}S"], "shots_on_target": games[f"{us}ST"],
            "corners": games[f"{us}C"], "fouls": games[f"{us}F"],
            "yellow": games[f"{us}Y"], "red": games[f"{us}R"],
            "half_time_goals": games[f"HT{us}G"], "half_time_conceded": games[f"HT{them}G"],
        })

    rows = pd.concat([team_rows("home", "H", "A", home_elo), team_rows("away", "A", "H", away_elo)])
    rows = rows.sort_values(["team", "date"]).reset_index(drop=True)
    for column in MODELS["+ all three"]:
        if column == "elo":  # already the Elo before the match
            continue
        if column in ["home_points", "away_points"]:
            # The last 5 matches at home (or away), then carried to the next matches.
            on_side = rows[rows["side"] == column[:4]]
            average = on_side.groupby("team")[column].transform(
                lambda values: values.rolling(5, min_periods=1).mean()
            ).reindex(rows.index).groupby(rows["team"]).ffill()
        else:
            average = rows.groupby("team")[column].transform(
                lambda values: values.rolling(5, min_periods=1).mean()
            )
        # shift(1): use the matches before this one, never the match itself.
        rows[column] = average.groupby(rows["team"]).shift(1)
    for side in ["home", "away"]:
        form = rows[rows["side"] == side].set_index("match")[MODELS["+ all three"]]
        games = games.join(form.add_prefix(f"{side}_form_"))
    return games


def test_model(games, form, year):
    """Return, for each match of one season: was the guess right, and how wrong the chances were."""
    start = pd.Timestamp(f"{year}-08-01")
    # The last test is the same as in train_model.py: all matches since August 2025.
    last = start == pd.Timestamp(TEST_START)
    end = pd.Timestamp.max if last else start + pd.DateOffset(years=1)
    columns = [f"{side}_form_{name}" for side in ["home", "away"] for name in form]
    train = games[games["date"] < start]
    test = games[(games["date"] >= start) & (games["date"] < end)]
    model = new_model().fit(train[columns], train["FTR"])
    chances = pd.DataFrame(model.predict_proba(test[columns]), index=test.index,
                           columns=model.classes_)
    real = pd.get_dummies(test["FTR"]).reindex(columns=chances.columns).astype(bool)
    return pd.DataFrame({
        "league": test["league"], "year": year,
        "right": chances.idxmax(axis=1) == test["FTR"],
        # Log loss: low when the model gave a big chance to the real result.
        "log_loss": -np.log(chances.where(real).max(axis=1)),
    })


def show(title, results, keep):
    now = results["model now"][keep]
    print(f"\n{title}: {len(now)} matches")
    table = {}
    for name, result in results.items():
        result = result[keep]
        change = result["right"].astype(float) - now["right"]
        loss_change = result["log_loss"] - now["log_loss"]
        table[name] = {
            "right %": 100 * result["right"].mean(),
            "change": 100 * change.mean(),
            # A change smaller than its "luck" number can be only luck.
            "luck +-": 100 * 1.96 * change.std() / len(change) ** 0.5,
            "log loss": result["log_loss"].mean(),
            "loss change": loss_change.mean(),
            "loss luck +-": 1.96 * loss_change.std() / len(change) ** 0.5,
        }
    print(pd.DataFrame(table).T.round(
        {"right %": 2, "change": 2, "luck +-": 2, "log loss": 4, "loss change": 5, "loss luck +-": 5}
    ).to_string())


def main():
    games = add_form(read_matches())
    last_year = pd.Timestamp(TEST_START).year
    results = {
        name: pd.concat([test_model(games, form, year)
                         for year in range(FIRST_TEST_YEAR, last_year + 1)])
        for name, form in MODELS.items()
    }
    now = results["model now"]
    newest = now["year"] == last_year
    show("Same test as the real model (since August 2025)", results, newest)
    show("  only the 5 leagues", results, newest & ~now["league"].isin(EUROPEAN))
    for league in EUROPEAN:
        show(f"  only {league}", results, newest & (now["league"] == league))
    show(f"Older seasons ({FIRST_TEST_YEAR} to {last_year})", results, ~newest)
    print("\nRight % in each season (2016 = season 2016/17, the last one = since August 2025)")
    print(pd.DataFrame({
        name: 100 * result.groupby("year")["right"].mean() for name, result in results.items()
    }).round(1).to_string())


if __name__ == "__main__":
    main()
