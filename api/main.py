from datetime import date
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Football predictions (sample data)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
)


class Prediction(BaseModel):
    fixture_id: int
    league: str
    match_date: date
    home_team: str
    away_team: str
    prob_home: float
    prob_draw: float
    prob_away: float
    predicted_result: Literal["H", "D", "A"]


SAMPLES = [
    Prediction(
        fixture_id=1, league="premier-league", match_date=date(2027, 1, 9),
        home_team="Arsenal", away_team="Everton",
        prob_home=0.60, prob_draw=0.24, prob_away=0.16, predicted_result="H",
    ),
    Prediction(
        fixture_id=2, league="la-liga", match_date=date(2027, 1, 9),
        home_team="Sevilla", away_team="Barcelona",
        prob_home=0.24, prob_draw=0.26, prob_away=0.50, predicted_result="A",
    ),
    Prediction(
        fixture_id=3, league="serie-a", match_date=date(2027, 1, 10),
        home_team="Roma", away_team="Lazio",
        prob_home=0.32, prob_draw=0.38, prob_away=0.30, predicted_result="D",
    ),
    Prediction(
        fixture_id=4, league="bundesliga", match_date=date(2027, 1, 10),
        home_team="Bayern Munich", away_team="Borussia Dortmund",
        prob_home=0.54, prob_draw=0.25, prob_away=0.21, predicted_result="H",
    ),
    Prediction(
        fixture_id=5, league="ligue-1", match_date=date(2027, 1, 11),
        home_team="Lyon", away_team="Paris Saint-Germain",
        prob_home=0.21, prob_draw=0.23, prob_away=0.56, predicted_result="A",
    ),
]


@app.get("/predictions")
def predictions(league: str | None = None) -> list[Prediction]:
    """Return fictional matches, optionally filtered by league slug."""
    if league is None:
        return SAMPLES
    return [match for match in SAMPLES if match.league == league]
