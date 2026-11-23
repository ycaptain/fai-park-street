import heapq, json, gzip

C = json.load(open("../campus/clock.json"))


def search(eta):
    edges = {}
    for j, l in enumerate("GO"):
        ready = 180 + (C["R"][2] if j else 0)
        ride = C[l][2]
        walk = (360, 540)[j]
        costs = [ready, eta[j] - ready - ride - walk, ride, walk]
        assert min(costs) >= 0
        nodes = ["Park", l + " platform", l + " boarded", l + " exit", "Curry"]
        for a, b, c in zip(nodes, nodes[1:], costs):
            edges.setdefault(a, []).append((b, c, j))
    frontier = [(0, -1, "Park")]
    trace = []
    while frontier:
        g, j, node = heapq.heappop(frontier)
        trace.append([node, g])
        if node == "Curry":
            return j, g, trace
        for b, c, k in edges[node]:
            heapq.heappush(frontier, (g + c, k, b))


idx = json.load(open("../campus/example.json"))["index"]
for i, r in enumerate(map(json.loads, gzip.open("../campus/rides_test.gz", "rt"))):
    eta = r["eta"]
    j, g, t = search(eta)
    assert j == int(eta[0] > eta[1]) and g == min(eta)
    if i == idx:
        example = t
assert i + 1 == 9463
json.dump(dict(matches=i + 1, trace=example), open("ucs.json", "w"))
print(example)
