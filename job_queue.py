"""Store vacancy leads and application statuses in a local SQLite database."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


STATUSES = ("new", "ready", "applied", "rejected", "interview", "closed")
REQUIRED_FIELDS = ("url", "company", "title", "track")
SCHEMA = """
CREATE TABLE IF NOT EXISTS vacancies (
    id INTEGER PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    company TEXT NOT NULL,
    title TEXT NOT NULL,
    track TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'ready', 'applied', 'rejected', 'interview', 'closed')),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def canonical_url(value):
    parts = urlsplit(value.strip())
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("url must be an HTTPS job page without credentials")
    port = parts.port
    if port not in (None, 443):
        raise ValueError("url must use the default HTTPS port")
    query = [(key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_") and key.lower() not in {"gclid", "fbclid"}]
    return urlunsplit(("https", parts.hostname.lower(), parts.path or "/", urlencode(query), ""))


def read_batch(source):
    """Validate the entire batch before making any changes to the database."""
    entries = {}
    for number, line in enumerate(source, 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError("expected an object")
            for key in REQUIRED_FIELDS:
                if not isinstance(item.get(key), str) or not item[key].strip():
                    raise ValueError(f"{key} must be a nonempty string")
            url = canonical_url(item["url"])
            entries[url] = (url, item["company"].strip(), item["title"].strip(), item["track"].strip())
        except ValueError as error:
            raise ValueError(f"line {number}: {error}") from error
    return entries.values()


def run(args):
    with closing(sqlite3.connect(args.db)) as connection, connection:
        connection.row_factory = sqlite3.Row
        connection.execute(SCHEMA)
        if args.command == "import":
            with args.file.open(encoding="utf-8-sig") as source:
                entries = read_batch(source)
            cursor = connection.executemany("""
                INSERT INTO vacancies (url, company, title, track)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(url) DO NOTHING
            """, entries)
            print(f"Added {cursor.rowcount} vacancy records.")
        elif args.command == "list":
            if args.status:
                rows = connection.execute(
                    "SELECT * FROM vacancies WHERE status = ? ORDER BY id", (args.status,))
            else:
                rows = connection.execute("SELECT * FROM vacancies ORDER BY id")
            for row in rows:
                print(json.dumps(dict(row), ensure_ascii=False))
        else:
            changed = connection.execute("""
                UPDATE vacancies SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?
            """, (args.status, args.id)).rowcount
            if not changed:
                raise ValueError(f"vacancy {args.id} does not exist")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("vacancies.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Import a UTF-8 JSON Lines batch")
    importer.add_argument("file", type=Path)
    listing = commands.add_parser("list", help="Export matching records as JSON Lines")
    listing.add_argument("--status", choices=STATUSES)
    update = commands.add_parser("status", help="Set the status of an existing vacancy")
    update.add_argument("id", type=int)
    update.add_argument("status", choices=STATUSES)
    try:
        run(parser.parse_args())
    except (OSError, sqlite3.Error, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
