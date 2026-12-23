"""SQLite submission storage and snapshot CSV exports."""
from contextlib import closing, contextmanager
import json
import sqlite3
import tempfile
from submission_csv import write_csv

def connect(path):
    con = sqlite3.connect(path, timeout=10)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS submissions (id INTEGER PRIMARY KEY, created_at TEXT, name TEXT, agency TEXT, payload TEXT)")
    except BaseException:
        con.close()
        raise
    return con


@contextmanager
def export_file(connection_factory, writer=write_csv):
    with tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b") as output:
        with closing(connection_factory()) as con:
            con.execute("BEGIN")
            writer(lambda: con.execute("SELECT created_at, payload FROM submissions ORDER BY id"), output)
        output.seek(0)
        yield output


def save_submission(connection_factory, created, submission):
    with closing(connection_factory()) as connection:
        with connection:
            cursor = connection.execute(
                "INSERT INTO submissions (created_at, name, agency, payload) VALUES (?, ?, ?, ?)",
                (created, submission["name"], submission["agency"], json.dumps(submission, ensure_ascii=False)))
            identifier = cursor.lastrowid
    return identifier
