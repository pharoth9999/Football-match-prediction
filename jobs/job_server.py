"""A small web server that lets n8n start our Python files.

n8n cannot run Spark or Python itself, so it sends a request like this:
    POST http://spark-jobs:8000/run/clean_matches.py
The server runs the file, waits until it is finished, and then answers:
    200 = the file finished        500 = the file stopped with an error
n8n waits for the answer, so the next step never starts too early.

docker-compose.yml starts it: once with Spark and once with scikit-learn.
    ALLOWED_FILES = the only files it may run
    RUN_WITH      = the command that runs a file, such as "python"
"""
import json
import os
import re
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

ALLOWED_FILES = os.environ["ALLOWED_FILES"].split()
RUN_WITH = os.environ["RUN_WITH"].split()

# A log line of Spark starts like this: 27/01/01 14:53:15 INFO
SPARK_LOG = re.compile(r"\d\d/\d\d/\d\d \d\d:\d\d:\d\d (INFO|WARN) ")

# Only one file runs at a time, because they write to the same tables.
busy = Lock()


def run_file(name):
    """Run one file. Return its exit code (0 = no error) and what it printed."""
    print(f"--- start {name}", flush=True)
    process = subprocess.Popen(
        RUN_WITH + [name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace",
    )
    lines = []
    for line in process.stdout:
        print(line, end="", flush=True)  # for "docker compose logs"
        lines.append(line.rstrip())
    code = process.wait()
    print(f"--- end {name}, exit code {code}", flush=True)
    return code, lines


def error_line(lines):
    """Find the Python error, such as "ValueError: ...", to show it in n8n."""
    for line in reversed(lines):
        if re.match(r"[A-Za-z_.]+(Error|Exception): ", line):
            return line
    return "Read the output to find the error."


class Handler(BaseHTTPRequestHandler):
    def answer(self, status, **data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        """Docker uses this to check that the server is ready."""
        self.answer(200, files=ALLOWED_FILES)

    def do_POST(self):
        name = self.path.removeprefix("/run/")
        if name not in ALLOWED_FILES:
            self.answer(404, message=f"Unknown file: {name}")
            return
        if not busy.acquire(blocking=False):
            self.answer(409, message="Another file is still running. Wait and try again.")
            return
        try:
            code, lines = run_file(name)
        finally:
            busy.release()
        # Leave out the many log lines of Spark. "docker compose logs" has everything.
        output = [line for line in lines if not SPARK_LOG.match(line)][-40:]
        if code == 0:
            self.answer(200, file=name, output=output)
        else:
            self.answer(500, message=f"{name} failed. {error_line(lines)}", output=output)

    def log_message(self, *args):
        """Do not print a line for each request."""


if __name__ == "__main__":
    print("Ready to run:", ", ".join(ALLOWED_FILES), flush=True)
    try:
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)
