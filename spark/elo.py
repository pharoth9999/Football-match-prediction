"""Elo: one number that shows how strong a team is.

Every team starts at 1500. After each match the winner takes some points from
the loser. Beating a strong team gives more points than beating a weak team.
"""
START = 1500.0         # Elo of a team in its first match
K = 20                 # the most points a team can win or lose in one match
HOME_ADVANTAGE = 60    # extra points for the home team, because home teams win more often


def expected_score(home_elo, away_elo):
    """Return the score we expect for the home team, from 0 (loss) to 1 (win)."""
    difference = away_elo - (home_elo + HOME_ADVANTAGE)
    return 1 / (1 + 10 ** (difference / 400))


def elo_change(home_elo, away_elo, home_goals, away_goals):
    """Return the points the home team wins. The away team loses the same points."""
    if home_goals > away_goals:
        score = 1
    elif home_goals == away_goals:
        score = 0.5
    else:
        score = 0
    return K * (score - expected_score(home_elo, away_elo))


def add_elo(spark, games):
    """Add home_elo and away_elo: the Elo of both teams BEFORE each match.

    Each result changes the Elo used in the next match, so we go through the
    matches one by one in a normal Python loop.
    """
    key = ["match_date", "home_team_id", "away_team_id"]
    ordered = games.select("league", *key, "home_goals", "away_goals").orderBy(*key).collect()

    rows = []
    for league in sorted({game.league for game in ordered}):
        elo = {}  # team_id -> Elo now. Each league starts with its own empty list.
        for game in ordered:
            if game.league != league:
                continue
            home = elo.get(game.home_team_id, START)
            away = elo.get(game.away_team_id, START)
            # Save the Elo first, then change it with the result.
            rows.append((game.match_date, game.home_team_id, game.away_team_id, home, away))
            if game.home_goals is not None:  # empty = not played yet
                change = elo_change(home, away, game.home_goals, game.away_goals)
                elo[game.home_team_id] = home + change
                elo[game.away_team_id] = away - change

    schema = ("match_date date, home_team_id int, away_team_id int, "
              "home_elo double, away_elo double")
    return games.join(spark.createDataFrame(rows, schema), key)
