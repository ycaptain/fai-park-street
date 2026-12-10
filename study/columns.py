"""Column order from campus.routes.features. Each pair is (Green, Orange)."""

# The first seven columns are shared. Each line adds 11 summaries and
# three six-column train slots. Summary drops the slots on both lines.
HEADWAY = (14, 43)
STOP_COUNT = (15, 44)
ETA = (16, 45)
CANDIDATES = (17, 46)
SUMMARY = (*range(18), *range(36, 47))
GROUPS = ("both", "green_only", "orange_only", "neither")


def missing_trains(features):
    return features[:, CANDIDATES] == 0
