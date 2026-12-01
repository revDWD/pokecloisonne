"""Stage 8: the difficulty ceiling.

After the pattern is generated and reviewed (scoring.py), if its ASSEMBLY DIFFICULTY score (0-100, higher =
harder) exceeds --max-difficulty (or the art wires exceed --max-wires), walls are removed in order of least
importance until it fits or nothing more may be dropped:

    1  colour-only walls (a colour step with no ink on it)
    2  thin lines that were promoted to walls
    3  structural walls, smallest cell first
    never: the silhouette (subject / background boundary) and feature (eye) regions

Removing a wall merges the two cells it separated.  The search is a bisection on how many walls to drop,
so a pattern that is already under the ceiling costs a single evaluation."""
import numpy as np
import cv2

from .regions import adjacency, dist_to

CLASS_NAME = {0: 'colour-only walls', 1: 'promoted thin lines', 2: 'structural walls'}


def rank_merges(c):
    """-> [(a, b, class)] cheapest first, from the prepared context of run.interpret"""
    lab = c.labels2
    subj = set(c.subj_ids)
    prot = set(c.protect)
    near = dist_to(c.ink_all) <= 2.0
    adj = adjacency(lab, near)
    prom = cv2.dilate(c.promoted.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    adj_p = adjacency(lab, prom)
    area = np.bincount(lab.ravel())
    out = []
    for (a, b), (L, f) in adj.items():
        if a not in subj or b not in subj or a in prot or b in prot:
            continue
        if L < 6:
            continue
        if f < 0.3:
            k = 0
        elif adj_p.get((a, b), (0, 0))[1] >= 0.5:
            k = 1
        else:
            k = 2
        out.append((k, int(min(area[a], area[b])), a, b))
    out.sort()
    return [(a, b, k) for k, _ar, a, b in out]


def assembly_score(rev):
    return float(rev.manufacturability['scores']['assembly']['score'])


def fit(evaluate, ranked, max_difficulty, max_wires):
    """evaluate(k) -> (score, wires, payload) with the first k ranked merges applied.
    Returns (k, payload, trace) where trace = [(k, score, wires)]."""
    trace = []

    def ok(sc, nw):
        return (max_difficulty is None or sc <= max_difficulty) and (max_wires is None or nw <= max_wires)

    sc, nw, pl = evaluate(0)
    trace.append((0, sc, nw))
    if ok(sc, nw) or not ranked:
        return 0, pl, trace
    lo, hi = 0, len(ranked)
    scH, nwH, plH = evaluate(hi)
    trace.append((hi, scH, nwH))
    if not ok(scH, nwH):
        if scH >= sc:
            return 0, pl, trace                     # cannot fit, and dropping walls does not help: keep them all
        return hi, plH, trace                       # cannot fit: everything droppable has been dropped
    best = (hi, plH)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        s2, n2, p2 = evaluate(mid)
        trace.append((mid, s2, n2))
        if ok(s2, n2):
            hi, best = mid, (mid, p2)
        else:
            lo = mid
    return best[0], best[1], trace
