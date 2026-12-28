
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

### Other commands

| Command | What it does |
|---|---|
| `docker compose ps` | Shows if both services are running |
| `docker compose logs n8n` | Shows n8n messages, useful for errors |
| `docker compose down` | Stops both services and keeps the data |
| `docker compose down -v` | **Deletes all the data.** Use it only to start again from zero |
