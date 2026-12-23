"""Create only missing tables and seed a fresh teaching database on request."""
import argparse
from datetime import timedelta
from pathlib import Path

from app import app, database, insert_order, today


def initialize(sample=False):
    with database() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(5162026)")
        cur.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        cur.execute('SELECT EXISTS (SELECT 1 FROM public."BookOrder")')
        if not sample or cur.fetchone()[0]:
            return
        current = today()
        # Fictional guests, non-dialable dummy numbers and relative dates.
        examples = [
            ("余小禾", "T1", -8, -5), ("何小光", "C1", 10, 12),
            ("陳曉月", "A2", -3, -1), ("吳小雨", "T5", 7, 9),
            ("葉青林", "B1", -2, 1), ("李星辰", "J2", 5, 8),
            ("林小夏", "T2", 0, 2), ("江小川", "J1", 2, 5),
        ]
        for n, (name, room, start, end) in enumerate(examples, 1):
            insert_order(cur, current + timedelta(days=start), current + timedelta(days=end),
                         name, f"00000000{n:02d}", room)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true", help="Add fictional orders if empty.")
    with app.app_context():
        initialize(parser.parse_args().sample)
    print("Hotel tables ready.")
