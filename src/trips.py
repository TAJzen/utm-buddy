"""Plan a trip by the clock: next bus, waiting, riding and walking.

`src/routing.py` holds the timetable data and the clock-free planner from the
design contract. Times at stops between two terminals are estimates.
"""

import heapq
from datetime import datetime, timedelta
from functools import lru_cache
from itertools import count

from src.routing import _DATA, day_type, running

WALK_EFFORT = 2     # A minute on foot counts as 2, so a short wait beats a long walk.
UPHILL_EFFORT = 3.9
DOWNHILL_EFFORT = 1
CHANGE_EFFORT = 6   # Extra cost of changing buses.
READY = 3           # Minutes needed to reach the first stop.
LAST_WALK = 30      # Longest walk to suggest.
NOTES = _DATA["student_notes"]


def _minute(text):
    return int(text[:2]) * 60 + int(text[3:])


@lru_cache(maxsize=1)
def _walks():
    walks = {}
    for a, b, minutes, a_stop, b_stop in _DATA["walks"]:
        walks.setdefault(a, []).append((b, minutes, a_stop, b_stop))
        walks.setdefault(b, []).append((a, minutes, b_stop, a_stop))
    return walks


def shortcut_walks(tips):
    """Approved student shortcuts as {place: {to: (minutes, directions)}}. The directions only fit one way round."""
    found = {}
    for tip in tips:
        for a, b, how in ((tip["from_id"], tip["to_id"], tip["how"]), (tip["to_id"], tip["from_id"], "")):
            known = found.setdefault(a, {}).get(b)
            if known is None or tip["minutes"] < known[0]:
                found[a][b] = (tip["minutes"], how)
    return found


def _walks_from(place, shortcuts):
    """Yield (to, minutes, from_stop, to_stop, directions). Directions are None unless students gave this walk."""
    ours = dict(shortcuts.get(place, ()))
    for to, minutes, from_stop, to_stop in _walks().get(place, ()):
        if to in ours and ours[to][0] < minutes:
            continue
        ours.pop(to, None)
        yield to, minutes, from_stop, to_stop, None
    for to, (minutes, how) in ours.items():
        yield to, minutes, "", "", how


@lru_cache(maxsize=16)
def _departures(weekday):
    """Every trip that runs on this day, as {stop: [(line, position)]}; line = (bus, service, stops, offsets, times)."""
    now = datetime(2024, 1, 1) + timedelta(days=weekday)  # 1 January 2024 was a Monday
    at_stop = {}
    for run in _DATA["runs"]:
        if run["days"] != day_type(now):
            continue
        for side in ("out", "back"):
            line = (run["bus"], run["service"], tuple(run[side]), tuple(run[side + "_minutes"]),
                    tuple(_minute(t) for t in running(run[side + "_times"], now)))
            for position, stop in enumerate(line[2][:-1]):
                at_stop.setdefault(stop, []).append((line, position))
    return at_stop


def _through(line, following):
    """Some rides carry on past the end of the line, such as KTR to CP by Bus F."""
    return next(((other, 0) for other, position in following.get(line[2][-1], ())
                 if other[0] == line[0] and position == 0 and other[2] != line[2]), None)


def find_trip(origin, destination, start, weekday, without=(), by_bus=False, longest_walk=LAST_WALK, shortcuts={}):
    """Return the easiest trip leaving after `start` (minutes after midnight), or None.

    A trip is a list of steps. Walks: mode, from, to, minutes, stops. Those
    from `shortcuts` also have `tip`, the student's directions. Bus rides
    also have the bus, the terminal it left, when it left, boarding and arrival.
    """
    buses, order = _departures(weekday), count()
    queue, done = [(0, next(order), start, origin, None, ())], set()
    while queue:
        cost, _, now, place, bus, steps = heapq.heappop(queue)
        if place == destination and (not by_bus or any(step["mode"] == "bus" for step in steps)):
            return list(steps)
        walked = bool(steps) and steps[-1]["mode"] == "walk"
        student = walked and "tip" in steps[-1]
        if (place, bus, walked, student) in done:
            continue
        done.add((place, bus, walked, student))
        # Measured walks are already the shortest on the map, so only a student shortcut may join another walk.
        if not walked or student or place in shortcuts:
            for to, minutes, from_stop, to_stop, tip in _walks_from(place, shortcuts):
                if minutes <= longest_walk and (not walked or student or tip is not None):
                    effort = (UPHILL_EFFORT if [place, to] in NOTES["uphill"]
                              else DOWNHILL_EFFORT if [place, to] in NOTES["downhill"] else WALK_EFFORT)
                    step = {"mode": "walk", "from": place, "to": to, "minutes": minutes,
                            "from_stop": from_stop, "to_stop": to_stop, "arrive": now + minutes}
                    if tip is not None:
                        step["tip"] = tip
                    heapq.heappush(queue, (cost + minutes * effort, next(order), now + minutes, to, bus,
                                           steps + (step,)))
        for line, position in buses.get(place, ()):
            if line[0][0] in without:
                continue
            ready = now + (READY if not steps else 1)
            left = next((t for t in line[4] if t + line[3][position] >= ready), None)
            if left is None:
                continue
            board = left + line[3][position]
            stops = list(zip(line[2][position + 1:], line[3][position + 1:]))
            carry_on = _through(line, buses)
            if carry_on:
                other = carry_on[0]
                again = next((t for t in other[4] if t >= left + line[3][-1]), None)
                if again is not None and again - left - line[3][-1] <= 5:
                    stops += [(s, again - left + m) for s, m in zip(other[2][1:], other[3][1:]) if s != place]
            for to, offset in stops:
                arrive = left + offset
                step = {"mode": "bus", "from": place, "to": to, "minutes": arrive - board, "bus": line[0],
                        "service": line[1], "terminal": line[2][0], "left": left, "board": board, "arrive": arrive}
                heapq.heappush(queue, (cost + arrive - now + (CHANGE_EFFORT if bus else 0), next(order), arrive, to,
                                       line[0], steps + (step,)))
    return None


def same_ride(step, weekday):
    """All buses that make this ride about as quickly, and when they reach the stop."""
    services, times = {step["service"]}, set()
    for line, position in _departures(weekday).get(step["from"], ()):
        if step["to"] in line[2][position + 1:]:
            ride = line[3][line[2].index(step["to"], position + 1)] - line[3][position]
            if ride <= step["minutes"] + 4:
                services.add(line[1])
                times.update(t + line[3][position] for t in line[4])
        elif line[1] == step["service"] and line[2][0] == step["terminal"]:
            times.update(t + line[3][position] for t in line[4])
    if {"Bus E1/E3/E5", "Bus E2/E4/E6"} <= services:
        services = services - {"Bus E1/E3/E5", "Bus E2/E4/E6"} | {"Bus E"}
    return sorted(services), sorted(times)


def breaks(times, shortest=50, until=19 * 60):
    """Daytime gaps with no bus, as [(from, to)]."""
    return [(a, b) for a, b in zip(times, times[1:]) if b - a >= shortest and b <= until]


def walk_minutes(origin, destination, shortcuts={}):
    return next((m for to, m, *_ in _walks_from(origin, shortcuts) if to == destination and m <= LAST_WALK), None)
