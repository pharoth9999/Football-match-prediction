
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

You can run step 3 again at any time. It adds only new teams and matches, and every `team_id` stays the same.

The code is in the `spark` folder. After you change a Python file there, run it again. You do not need to build again.

### Other commands

| Command | What it does |
|---|---|
| `docker compose ps` | Shows if both services are running |
| `docker compose logs n8n` | Shows n8n messages, useful for errors |
| `docker compose down` | Stops both services and keeps the data |
| `docker compose down -v` | **Deletes all the data.** Use it only to start again from zero |
