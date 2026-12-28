"""Walking and bus journeys: Dijkstra over directed links (design section 3.2)."""

import heapq
import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from itertools import count
from pathlib import Path
from urllib.parse import urlencode

LINKS = Path(__file__).resolve().parents[1] / "data" / "route_links.json"
TRANSFER_PENALTY = 3
WAIT = 7  # Rough wait for each real bus, so short trips are walked.
WALK_EFFORT = 1.5  # A minute on foot counts more than a minute on the bus.
_DATA = json.loads(LINKS.read_text(encoding="utf-8"))
VERIFIED = {"official", "community_approved"}
MAP_SOURCE = _DATA["source"]
WALK_SOURCE = _DATA["walk_source"]


def place_name(place_id):
    return _DATA["places"].get(place_id, {"name": place_id})["name"]


def place_aliases():
    return {alias: place_id for place_id, place in _DATA["places"].items() for alias in place["aliases"]}


def bus_stop(place_id):
    """The stop on the shuttle map that serves this place."""
    return _DATA["same_stop"].get(place_id, place_id)


def maps_link(origin_id, destination_id):
    """A Google Maps directions link, or None when the destination has no searchable name."""
    start, end = (_DATA["places"].get(p, {}).get("maps_query") for p in (origin_id, destination_id))
    if not end:
        return None
    query = {"api": 1, "origin": start, "destination": end, "travelmode": "walking"}
    # Without a start, Google Maps uses the student's own location.
    return "https://www.google.com/maps/dir/?" + urlencode({k: v for k, v in query.items() if v})


def place_link(place_id):
    name = _DATA["places"].get(place_id, {}).get("maps_query")
    return name and "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": name})


def malaysia_now():
    return datetime.now(timezone(timedelta(hours=8)))


def day_type(now):
    return "weekend" if now.weekday() >= 5 else "weekday"


def _trips(origin_id, destination_id, day):
    """Yield (stops, run, terminal, times) for each bus that serves this ride without a change."""
    for run in _DATA["runs"]:
        stops, turn = run["out"] + run["back"][1:], len(run["out"]) - 1
        gaps = [(j - i, i) for i, a in enumerate(stops) if a == origin_id
                for j, b in enumerate(stops) if b == destination_id and j > i]
        if run["days"] == day and gaps:
            gap, start = min(gaps)
            outward = start < turn
            yield (gap, run, run["out"][0] if outward else run["back"][0],
                   run["out_times"] if outward else run["back_times"])


def buses_for(origin_id, destination_id, day, limit):
    """Names of the buses that make this ride in at most `limit` stops, such as ["Bus A", "Bus C"]."""
    names = {run["service"] for gap, run, _, _ in _trips(origin_id, destination_id, day) if gap <= limit}
    routes = {name for name in names if name.startswith("Bus E")}
    if len(routes) == 2:
        names = names - routes | {"Bus E"}
    return sorted(names)


def _running(times, now):
    # The Friday prayer break is printed on every weekday timetable.
    return [t for t in times if not (now.weekday() == 4 and "12:40" <= t < "14:00")]


def next_buses(origin_id, destination_id, now, limit, count=3):
    """Return (terminal, next departure times), or (terminal, []) when service is over for today."""
    leaving = sorted((t, terminal) for gap, _, terminal, times in _trips(origin_id, destination_id, day_type(now))
                     if gap <= limit for t in _running(times, now) if t >= now.strftime("%H:%M"))
    if not leaving:
        return None, []
    terminal = leaving[0][1]
    return terminal, list(dict.fromkeys(t for t, place in leaving if place == terminal))[:count]


def first_bus(origin_id, destination_id, limit):
    """The first weekday departure as (time, terminal), or None."""
    return min(((times[0], terminal) for gap, _, terminal, times in _trips(origin_id, destination_id, "weekday")
                if gap <= limit), default=None)


def bus_departures(letter, now, count=3):
    """Next departures of one bus from each end of its route, as [(terminal, times)]."""
    ends = {}
    for run in _DATA["runs"]:
        if run["bus"][0] == letter and run["days"] == day_type(now):
            for place, times in ((run["out"][0], run["out_times"]), (run["back"][0], run["back_times"])):
                ends.setdefault(place, set()).update(t for t in _running(times, now) if t >= now.strftime("%H:%M"))
    return [(place, sorted(times)[:count]) for place, times in ends.items() if times]


def _load_links():
    """Bus and foot links, plus the measured walks in both directions."""
    links = list(_DATA["links"])
    for number, (a, b, minutes, a_stop, b_stop) in enumerate(_DATA["walks"], 1):
        for start, end, start_stop, end_stop, way in ((a, b, a_stop, b_stop, "A"), (b, a, b_stop, a_stop, "B")):
            links.append({
                "link_id": f"WALK-{number:04}{way}", "from_id": start, "to_id": end, "mode": "walk",
                "service_id": None, "weight": minutes, "cost_basis": "estimated_minutes", "status": "official",
                "source_url": WALK_SOURCE["url"], "checked_at": WALK_SOURCE["checked_at"],
                "from_stop": start_stop, "to_stop": end_stop, "measured": True,
            })
    return links


def _graph(links, demo, day):
    wanted = {"synthetic_demo"} if demo else VERIFIED
    graph = {}
    for link in links:
        if link["status"] in wanted and link.get("days") in (None, day):
            if link["weight"] < 0:
                raise ValueError(f"Negative route cost: {link['link_id']}")
            graph.setdefault(link["from_id"], []).append(link)
    return graph


@lru_cache(maxsize=4)
def _saved_graph(demo, day):
    return _graph(_load_links(), demo, day)


def plan_route(origin_id, destination_id, demo=False, links=None, day="weekday"):
    """Return status, legs, transfer_count and cost_basis.

    Uses verified links only, or sample links only when `demo` is true; the two
    are never mixed. Returns None when there is no route data to search.
    """
    graph = _saved_graph(demo, day) if links is None else _graph(links, demo, day)
    if not graph:
        return None

    # State is (place, last bus service, arrived by a measured walk). Keeping the service means
    # a change of bus is counted even after a walk.
    order = count()
    queue = [(0, 0, next(order), origin_id, None, ())]
    done = set()
    while queue:
        cost, transfers, _, place, service, path = heapq.heappop(queue)
        if place == destination_id:
            return {
                "status": "ok",
                "legs": [{**{k: link[k] for k in ("from_id", "to_id", "mode", "service_id")},
                          "minutes": link["weight"], "measured": link.get("measured", False),
                          "from_stop": link.get("from_stop"), "to_stop": link.get("to_stop")} for link in path],
                "transfer_count": transfers,
                "cost_basis": "estimated_minutes",
                "total_cost": cost,
            }
        walked = bool(path) and path[-1].get("measured", False)
        if (place, service, walked) in done:
            continue
        done.add((place, service, walked))
        for link in graph.get(place, ()):
            if walked and link.get("measured"):
                continue  # A measured walk already goes the whole way.
            bus = link["mode"] == "bus"
            riding = link["service_id"] if bus else service
            change = service is not None and riding != service
            boards = bus and not demo and (not path or path[-1]["service_id"] != riding)
            heapq.heappush(queue, (
                cost + link["weight"] * (WALK_EFFORT if link.get("measured") else 1) + (TRANSFER_PENALTY if change else 0) + (WAIT if boards else 0),
                transfers + change, next(order), link["to_id"], riding, path + (link,),
            ))
    return {"status": "no_route", "legs": [], "transfer_count": 0,
            "cost_basis": "estimated_minutes", "total_cost": None}
