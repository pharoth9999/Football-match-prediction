import os
from datetime import date, datetime
from pathlib import Path
from typing import Literal

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from pydantic import BaseModel

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
app = FastAPI(title="Football predictions")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
)


def query(sql, **params):
    try:
        with psycopg.connect(
            host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
            port=os.getenv("POSTGRES_HOST_PORT", "5433"),
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            connect_timeout=5,
            row_factory=dict_row,
        ) as conn:
            return conn.execute(sql, params).fetchall()
    except psycopg.OperationalError as exc:
        raise HTTPException(503, "Database unavailable") from exc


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


class Team(BaseModel):
    team_id: int
    team_name: str
    league: str


class TeamForm(BaseModel):
    team_id: int
    as_of_date: date
    avg_points_5: float | None
    avg_goals_5: float | None
    avg_shots_5: float | None
    avg_shots_on_target_5: float | None
    avg_corners_5: float | None
    home_points_5: float | None
    away_points_5: float | None
    elo: float | None


class Season(BaseModel):
    season: str
    home_win_share: float
    draw_share: float
    away_win_share: float


class ModelResult(BaseModel):
    model_name: str
    accuracy: float
    baseline_accuracy: float
    test_matches: int
    trained_at: datetime


@app.get("/predictions")
def predictions(league: str | None = None) -> list[Prediction]:
    return query("""
        SELECT f.fixture_id, f.league, f.match_date,
               h.team_name AS home_team, a.team_name AS away_team,
               p.prob_home, p.prob_draw, p.prob_away, p.predicted_result
        FROM predictions p
        JOIN fixtures f USING (fixture_id)
        JOIN teams h ON h.team_id = f.home_team_id
        JOIN teams a ON a.team_id = f.away_team_id
        WHERE (%(league)s::text IS NULL OR f.league = %(league)s)
        ORDER BY f.match_date, f.fixture_id
    """, league=league)


@app.get("/teams")
def teams(league: str | None = None) -> list[Team]:
    """Teams with matches or fixtures in the current July–June season."""
    return query("""
        WITH games AS (
            SELECT match_date, home_team_id, away_team_id FROM matches
            UNION ALL
            SELECT match_date, home_team_id, away_team_id FROM fixtures
        ), season AS (
            SELECT date_trunc('year', CURRENT_DATE - interval '6 months')
                   + interval '6 months' AS start_date
        )
        SELECT team_id, team_name, league FROM teams
        WHERE (%(league)s::text IS NULL OR league = %(league)s)
          AND team_id IN (
              SELECT unnest(ARRAY[home_team_id, away_team_id])
              FROM games CROSS JOIN season
              WHERE match_date >= start_date
                AND match_date < start_date + interval '1 year'
          )
        ORDER BY league, team_name
    """, league=league)


@app.get("/teams/{team_id}/form")
def team_form(team_id: int) -> TeamForm:
    rows = query("""
        SELECT * FROM team_form WHERE team_id = %(team_id)s
        ORDER BY as_of_date DESC LIMIT 1
    """, team_id=team_id)
    if not rows:
        raise HTTPException(404, "No form available for this team")
    return rows[0]


@app.get("/seasons")
def seasons(league: str | None = None) -> list[Season]:
    """Share of each outcome per season across the selected matches."""
    return query("""
        SELECT season,
               avg((result = 'H')::int) AS home_win_share,
               avg((result = 'D')::int) AS draw_share,
               avg((result = 'A')::int) AS away_win_share
        FROM matches
        WHERE (%(league)s::text IS NULL OR league = %(league)s)
        GROUP BY season ORDER BY max(match_date) DESC
    """, league=league)


@app.get("/model-result")
def model_result() -> ModelResult:
    rows = query("""
        SELECT * FROM model_results ORDER BY trained_at DESC, model_name LIMIT 1
    """)
    if not rows:
        raise HTTPException(404, "No model result available")
    return rows[0]
