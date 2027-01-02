## Run the PostgreSQL predictions API

First follow the database setup below. The API reads the project root `.env` and
connects to `127.0.0.1` on `POSTGRES_HOST_PORT` (default 5433). Keep Docker
running and ensure the tables in `sql/create_tables.sql` have been populated.
The API only reads these tables. It never inserts sample data.

From the project root, use Python 3.14 and run the following in Git Bash on Windows.

```bash
cd api
py -3.14 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
fastapi dev main.py
```

On macOS or Linux, use `python3 -m venv .venv` and `source .venv/bin/activate` instead
of the Windows environment commands. For later runs, just activate the environment in
`api` and run `fastapi dev main.py`.

Open [Swagger UI](http://127.0.0.1:8000/docs) and use **Try it out**.

| GET route | Response |
|---|---|
| [/predictions](http://127.0.0.1:8000/predictions) | Fixture ID, league, date, team names, probabilities and H/D/A result |
| [/teams](http://127.0.0.1:8000/teams) | Team IDs, names and leagues for clubs with matches or fixtures in the current July–June season |
| `/teams/{team_id}/form` | Most recent form by `as_of_date`. Use an ID from /teams |
| [/seasons](http://127.0.0.1:8000/seasons) | One row per season with home_win_share, draw_share and away_win_share from 0 to 1 |
| [/model-result](http://127.0.0.1:8000/model-result) | Latest model evaluation by `trained_at` |

Use `?league=serie-a` on /predictions, /teams or /seasons. Omit it for all
leagues combined. Unknown leagues return an empty list. Missing form or model
results return 404. Vue can call the API from localhost or 127.0.0.1 on port 5173.

## Start the database and n8n

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/). Open it and wait until it says it is running.

### First time only

1. In the project folder, make your own `.env` file:

   ```bash
   cp .env.example .env
   ```

2. Run this command two times. It prints a random password each time.

   ```bash
   openssl rand -hex 24
   ```

3. Open `.env`. Put the first value in `POSTGRES_PASSWORD` and the second in `N8N_ENCRYPTION_KEY`.

Do this before the first start. PostgreSQL saves the password on its first start, so a later change in `.env` does not change it.

Never upload `.env` to GitHub.

### Start

```bash
docker compose up -d
```

Open n8n at http://localhost:5678. The first time, n8n asks you to create an owner account. It is saved only on your computer.

### Connect n8n to PostgreSQL

In n8n, create a new credential, choose **Postgres**, and fill in:

| Field | Value |
|---|---|
| Host | `postgres` (not `localhost`) |
| Database | `premier_league` |
| User | `football` |
| Password | `POSTGRES_PASSWORD` from your `.env` |
| Port | `5432` |
| SSL | Disable |

Click **Save**. n8n tests the connection and shows a success message.

To connect from your own computer (pgAdmin, Python), use host `localhost` and port `5433`.

### Run the full pipeline with one click

One n8n workflow does all the steps below in this order: download (the 5 leagues, then the Champions League and Europa League), save the raw data, clean the matches, clean the fixtures, calculate team form, then train the model and predict. Each step waits until the step before it is finished.

1. Get the newest code, then start everything. The first time, this also builds Spark and the model, so it can take a few minutes. Then you can see "pull access denied" for a moment. That is normal: Docker finds no finished image, so it builds one.

   ```bash
   docker compose up -d
   ```

2. Create the tables. This keeps your data and is safe to run again. On Windows, use Git Bash.

   ```bash
   docker compose exec -T postgres psql -U football -d premier_league < sql/create_tables.sql
   ```

3. In n8n, import `workflows/football-pipeline.json`.
4. Open the five Postgres nodes (**Save Raw Results**, **Save Raw Fixtures**, **Save European Results**, **Save European Fixtures** and **Show Predictions**) and choose your Postgres credential.
5. Click **Execute workflow**. It takes a few minutes.

When it is finished, open **Show Predictions**. It has one row for each league. `predictions` should be the same number as `upcoming_matches`. A league with a break in its season can have 0.

n8n cannot run Spark or Python itself. So two small containers, `spark-jobs` and `model-jobs`, wait for a request from n8n, run the Python file and then answer (see `jobs/job_server.py`). If a step fails, its n8n node turns red and shows the error, and the next steps do not run. To see everything a step printed:

```bash
docker compose logs spark-jobs model-jobs
```

The sections below explain how to run each step by hand.

### Champions League and Europa League

Only `workflows/football-pipeline.json` downloads these two. In the data their `league` is `champions-league` or `europa-league`.

| Source | What we use | Shots and corners |
|---|---|---|
| [open-matchday](https://github.com/oladeeayo/open-matchday) | This season (2026/27): results and upcoming matches. Free for non-commercial use, with credit. | Yes |
| [openfootball/champions-league](https://github.com/openfootball/champions-league) | Old seasons: Champions League from 2011/12, Europa League from 2020/21 to 2024/25 | No, only goals |

- The Europa League of 2025/26 is missing, because openfootball has no file for it.
- A club has one `team_id` in all competitions. In the `teams` table, a club keeps its own league. `other` means a club from another country, such as Benfica.
- The sources write one club in many ways. `spark/europe_team_names.csv` changes them to one name. If Spark prints `LEFT OUT`, add the new name to this file and run the pipeline again.
- Old knockout matches use the score after 90 minutes, without extra time.

### Download the data of all 5 leagues

If you made your database before we had 5 leagues, update it first. This keeps your data and is safe to run again:

```bash
docker compose exec -T postgres psql -U football -d premier_league < sql/create_tables.sql
```

In n8n, import `workflows/rithi-download-match-data.json`. Open the two **Save** nodes, choose your Postgres credential, then click **Execute workflow**. You should get about 29,600 results and the upcoming matches of all 5 leagues. Running it again does not add duplicates.

### Clean the data with Spark

Spark runs in Docker, so you do not install Java or Python. Load the match data with n8n first.

1. Build Spark. Do this one time. It downloads a large file, so it can take a few minutes.

   ```bash
   docker compose build spark
   ```

2. Test that Spark can read the database. It shows the number of matches in each league and changes nothing.

   ```bash
   docker compose run --rm spark test_connection.py
   ```

3. Clean the data. This fills the `teams` and `matches` tables.

   ```bash
   docker compose run --rm spark clean_matches.py
   ```

4. Clean the upcoming matches. This fills the `fixtures` table.

   ```bash
   docker compose run --rm spark clean_fixtures.py
   ```

5. Calculate team form. This fills the `team_form` table.

   ```bash
   docker compose run --rm spark team_form.py
   ```

You can run steps 3, 4 and 5 again at any time, in this order. Steps 3 and 4 add only new rows, and every `team_id` stays the same. Step 5 calculates the whole `team_form` table again.

The code is in the `spark` folder. After you change a Python file there, run it again. You do not need to build again.

### Train the model and predict

Do the Spark steps first, because the model needs the `team_form` table.

1. Build the model container. Do this one time, and again only if `model/requirements.txt` changes.

   ```bash
   docker compose build model
   ```

2. Train, test and predict. This adds one row to `model_results` and fills the `predictions` table.

   ```bash
   docker compose run --rm model train_model.py
   ```

The model is logistic regression, one model for the 5 leagues and the two European competitions. It is tested on matches from August 2025, which it did not see in training. Then it trains again with all matches and predicts the upcoming ones. Run step 2 again after each new `team_form`.

#### Predicted score

The same step also saves three extra columns in `predictions`: `expected_home_goals`, `expected_away_goals` and `likely_score` (home team first, such as `1-0`). If you made your database before we had these columns, add them first. This keeps your data and is safe to run again:

```bash
docker compose exec -T postgres psql -U football -d premier_league < sql/create_tables.sql
```

- Two small Poisson models predict the goals of the home team and the away team. They use the same numbers as the main model and do not change it.
- The exact score is very hard to predict. On the test matches, the most likely score is right about 12% of the time. Always saying 1-1 is right about 11% of the time.
- The likely score can be different from the main prediction, such as 1-1 when a home win has the biggest chance. This is normal. 1-1 has the biggest chance in many matches, so the expected goals tell you more.

### Other commands

| Command | What it does |
|---|---|
| `docker compose ps` | Shows if the services are running |
| `docker compose logs n8n` | Shows n8n messages, useful for errors |
| `docker compose down` | Stops all services and keeps the data |
| `docker compose down -v` | **Deletes all the data.** Use it only to start again from zero |
