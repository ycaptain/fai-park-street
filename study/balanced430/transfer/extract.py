from pathlib import Path
import json, hashlib, gzip, duckdb, sys

db = duckdb.connect()
stations = {
    "Red": ["South", "knncl pktrm dwnxg"],
    "Green-D": ["West", "unsqu lech spmnl north haecl gover pktrm coecl"],
    "Orange": ["South", "welln sull ccmnl north haecl state dwnxg bbsta"],
}
manifest = {}
with gzip.open(sys.argv[1] + ".gz", "wt") as f:
    for directory in sys.argv[2:]:
        for p in sorted(Path(directory).glob("*.parquet")):
            rows = db.execute(
                """select route_id,direction,parent_station,trip_id,vehicle_id,start_time,stop_timestamp from read_parquet(?) where route_id in ('Green-D','Orange','Red') and direction in ('West','South') and parent_station is not null""",
                [str(p)],
            ).fetchall()
            events = sorted(
                (route[0] + s[6:], f"{k}/{v}/{u}", int(ts or 0))
                for route, d, s, k, v, u, ts in rows
                if d == stations[route][0] and s[6:] in stations[route][1].split()
            )
            manifest[p.stem] = [hashlib.sha256(p.read_bytes()).hexdigest(), len(events)]
            f.write(json.dumps([p.stem, events], separators=(",", ":")) + "\n")
Path(sys.argv[1] + ".json").write_text(json.dumps(manifest, indent=2))
