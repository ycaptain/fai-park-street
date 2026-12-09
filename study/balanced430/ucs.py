"""Check the point ETA rule against uniform-cost search on the two routes."""

import gzip
import heapq
import json
from pathlib import Path


def search(eta, clock):
    edges = {}
    for action, line in enumerate("GO"):
        ready = 180 + (clock["R"][2] if line == "O" else 0)
        ride = clock[line][2]
        walk = 360 if line == "G" else 540
        wait = eta[action] - ready - ride - walk
        durations = (ready, wait, ride, walk)
        if min(durations) < 0:
            raise ValueError(f"Negative edge cost on {line}: {durations}")
        path = ["Park", f"{line} platform", f"{line} boarded", f"{line} exit", "Curry"]
        for start, end, seconds in zip(path, path[1:], durations):
            edges.setdefault(start, []).append((end, seconds, action))

    # The action breaks ties in favor of Green (0).
    frontier = [(0, -1, "Park")]
    trace = []
    while frontier:
        elapsed, action, node = heapq.heappop(frontier)
        trace.append([node, elapsed])
        if node == "Curry":
            return action, elapsed, trace
        for end, seconds, route in edges[node]:
            heapq.heappush(frontier, (elapsed + seconds, route, end))
    raise ValueError("Neither route reaches Curry")


def main():
    campus = Path("../campus")
    clock = json.loads((campus / "clock.json").read_text())
    selected = json.loads((campus / "example.json").read_text())["index"]
    example = None
    with gzip.open(campus / "rides_test.gz", "rt") as trips:
        for count, trip in enumerate(map(json.loads, trips), start=1):
            eta = trip["eta"]
            action, elapsed, trace = search(eta, clock)
            assert action == int(eta[0] > eta[1]) and elapsed == min(eta)
            if count - 1 == selected:
                example = trace
    assert count == 9463 and example is not None
    Path("ucs.json").write_text(json.dumps(dict(matches=count, trace=example)))
    print(example)


if __name__ == "__main__":
    main()
