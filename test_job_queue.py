import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("job_queue.py")
OFFER = {
    "url": "https://careers.example.org/jobs?id=15",
    "company": "Example",
    "title": "Data Intern",
    "track": "analytics",
}


class QueueTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def cli(self, *args, expected=0):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPT), "--db",
             str(self.root / "jobs.db"), *args], capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        return result

    def batch(self, *entries):
        path = self.root / "batch.jsonl"
        path.write_text("\n".join(json.dumps(item) for item in entries), encoding="utf-8")
        return str(path)

    def test_reimport_keeps_applied_status(self):
        self.cli("import", self.batch(OFFER))
        self.cli("status", "1", "applied")
        tracked_offer = dict(OFFER, url=OFFER["url"] + "&utm_source=digest#details")
        self.cli("import", self.batch(tracked_offer))
        rows = self.cli("list", "--status", "applied").stdout.splitlines()
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0])["url"], OFFER["url"])
        self.assertEqual(self.cli("list").stdout.splitlines(), rows)

    def test_invalid_batch_is_atomic(self):
        self.cli("import", self.batch(OFFER, {"title": "Incomplete"}), expected=1)
        self.assertEqual(self.cli("list").stdout, "")

    def test_distinct_vacancy_ids_are_preserved(self):
        self.cli("import", self.batch(OFFER, dict(OFFER, url=OFFER["url"].replace("15", "16"))))
        self.assertEqual(len(self.cli("list").stdout.splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
