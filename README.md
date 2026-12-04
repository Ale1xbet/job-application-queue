# Job Application Queue

A local SQLite queue for job leads. Import a nightly batch, review new leads, and record application status. Reimporting a vacancy preserves its status and first-seen details.

## Run

Requires Python 3.10 or later. Uses only the standard library.

```sh
python job_queue.py import example.jsonl
python job_queue.py list --status new
python job_queue.py status 1 ready
python -m unittest -v
```

Each JSON Lines record must include an HTTPS vacancy URL and nonempty `company`, `title`, and `track` fields. The importer removes common tracking parameters and fragments while preserving query parameters that can identify the vacancy. Different URLs for the same posting are stored separately. A malformed record rejects the entire batch.

Statuses are `new`, `ready`, `applied`, `interview`, `rejected`, and `closed`. Use `--db PATH` before the command to select a different database. List commands return JSON Lines for scripting. The tool records the state you set and has no network dependencies.
