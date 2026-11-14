"""Export corridor observations, retaining only unambiguous event timestamps."""

import csv
import sys
from pathlib import Path
import duckdb
from pilot import DAYS, STATIONS


def extract(source, target, dates):
    db = duckdb.connect()
    db.read_parquet(str(source)).create_view("events")
    rows = db.execute(
        """
        SELECT service_date,train_id,op_id,event_type,planned_ts,
               CASE WHEN count(DISTINCT observed_ts)=1 THEN min(observed_ts) END
        FROM events WHERE service_date IN (SELECT unnest(?))
          AND op_id IN (SELECT unnest(?)) AND event_type IN ('A','D')
          AND planned_ts IS NOT NULL GROUP BY ALL ORDER BY ALL
    """,
        [dates, STATIONS],
    ).fetchall()
    with target.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["day", "train", "station", "event", "planned", "actual"])
        writer.writerows(rows)
    db.close()


if __name__ == "__main__":
    extract(Path(sys.argv[1]), Path(__file__).with_name("week-observed.csv"), DAYS)
