"""Predict the score (Pharoth): expected goals of both teams and the most likely score.

train_model.py uses this file. It does not change the main prediction (H, D or A).
The exact score is very hard to predict, so it is wrong most of the time.
"""
from math import exp, factorial

from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

MAX_GOALS = 5  # we look at each score from 0-0 to 5-5


def train_goal_models(matches, features):
    """Train two models: one for the home goals and one for the away goals."""
    def train(goals):
        return make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            # We tried alpha from 0 to 1 on season 2024/25. With 1 the model is too careful.
            PoissonRegressor(alpha=0.01, max_iter=1000),
        ).fit(matches[features], matches[goals])

    return train("home_goals"), train("away_goals")


def goal_chance(expected, goals):
    """Return the chance that a team scores exactly this number of goals (Poisson)."""
    return exp(-expected) * expected ** goals / factorial(goals)


def likely_scores(expected_home, expected_away, count=3):
    """Return the most likely scores, such as [("1-0", 0.12), ...]. Home goals are first."""
    chances = {
        f"{home}-{away}": goal_chance(expected_home, home) * goal_chance(expected_away, away)
        for home in range(MAX_GOALS + 1)
        for away in range(MAX_GOALS + 1)
    }
    return sorted(chances.items(), key=lambda score: score[1], reverse=True)[:count]


def predict_scores(models, matches, features):
    """Return (expected home goals, expected away goals, 3 likely scores) for each match."""
    if matches.empty:
        return []
    home_model, away_model = models
    return [
        (float(home), float(away), [score for score, chance in likely_scores(home, away)])
        for home, away in zip(
            home_model.predict(matches[features]), away_model.predict(matches[features])
        )
    ]


def test_scores(train, test, features):
    """Test on matches the models have not seen, and print the result."""
    scores = predict_scores(train_goal_models(train, features), test, features)
    real = [f"{home}-{away}" for home, away in zip(test["home_goals"], test["away_goals"])]
    first = sum(score == top[0] for score, (_, _, top) in zip(real, scores)) / len(real)
    top_3 = sum(score in top for score, (_, _, top) in zip(real, scores)) / len(real)
    # The simple guess: always say the score that happened most often before.
    usual = (train["home_goals"].astype(str) + "-" + train["away_goals"].astype(str)).mode()[0]

    print("\nScore test:")
    print(f"Likely score is right: {first:.1%}")
    print(f"Always '{usual}':          {real.count(usual) / len(real):.1%}")
    print(f"Real score in top 3:   {top_3:.1%}")
    for number, side in enumerate(["home", "away"]):
        expected = sum(score[number] for score in scores) / len(scores)
        print(f"Goals of the {side} team:  expected {expected:.2f}, "
              f"real {test[f'{side}_goals'].mean():.2f}")
