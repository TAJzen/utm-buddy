"""Shared entry point for UTM Buddy's chat UI and terminal demo."""

import argparse
import json
import re
from datetime import timedelta

from src.faq import FaqService
from src.replies import say
from src.routing import (
    MAP_SOURCE, WALK_SOURCE, bus_departures, bus_stop, buses_for, day_type, first_bus, malaysia_now, maps_link, next_buses,
    place_link, place_name, plan_route,
)
from src.spelling import correct
from src.understanding import SUPPORTED_LANGUAGES, understand


GREETING = re.compile(r"(?:hi|hey|hello|hai|halo|salam|assalamualaikum|good (?:morning|afternoon|evening)|你好|您好)(?: buddy| utm buddy| there)?[!.\s！。]*")
PLACE_ID = re.compile(r"\b(?:PLACE|DEMO)_[A-Z0-9_]+\b")
FILLER = re.compile(r"\b(?:from|to|the|at|in|near|i|am|m|my|is|it|s|dari|ke|di|saya|please)\b|[从到去在我是’']")


def _without_evidence(status, message, language):
    return {
        "status": status,
        "answer": say(message, language),
        "reply_language": language,
        "sources": [],
        "knowledge_status": None,
        "route": None,
        "gap_task_id": None,
    }


def _answer_question(text, language, faq):
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        reply_language = language if language in SUPPORTED_LANGUAGES else "en"
        return _without_evidence("clarify", "invalid", reply_language)

    understood = understand(text, language)
    if GREETING.fullmatch(text.strip().casefold()):
        return _without_evidence("answered", "hello", understood["reply_language"])
    if not (understood["origin_id"] or understood["destination_id"]):
        times = _bus_times(text, understood["reply_language"])
        if times:
            return times
    if understood["intent"] == "route":
        origin = understood["origin_id"]
        destination = understood["destination_id"]
        reply_language = understood["reply_language"]
        if destination and not origin:
            return _without_evidence("clarify", "ask_origin", reply_language)
        if origin and not destination:
            return _without_evidence("clarify", "ask_destination", reply_language)
        if not origin and not destination:
            return _without_evidence("clarify", "ask_both", reply_language)
        if understood["clarification_needed"]:
            return _without_evidence("clarify", "confirm_route", reply_language)
        return _route_answer(origin, destination, reply_language, faq.demo_answers)

    reply = faq._answer(text, understood)
    link = place_link(understood["place_id"])
    if reply["status"] == "fallback" and understood["intent"] == "place" and link:
        language = understood["reply_language"]
        return dict(reply, status="answered",
                    answer=say("find_place", language).format(place=place_name(understood["place_id"])),
                    sources=[{"title": "Google Maps", "url": link, "checked_at": None}])
    return reply


def _route_answer(origin, destination, language, demo):
    """Bus steps and next departures from UTM Fleet's timetable, plus a Google Maps link."""
    link = maps_link(origin, destination)
    maps = [{"title": "Google Maps", "url": link, "checked_at": None}] if link else []
    start, end = bus_stop(origin), bus_stop(destination)
    now = malaysia_now()
    day = day_type(now)
    route = plan_route(start, end, day=day)
    not_today = route["status"] == "no_route" and day == "weekend"
    if not_today:
        day = "weekday"
        route = plan_route(start, end)
    if start == end or route["status"] == "no_route":
        if demo and not start.startswith("PLACE_"):
            return _sample_route_answer(origin, destination, language)
        reply = _without_evidence("answered" if maps else "fallback", "use_maps" if maps else "no_route", language)
        return dict(reply, sources=maps, route=dict(route, status="no_route", legs=[]))

    rides = []
    for leg in route["legs"]:
        # Staying on the same bus, or walking on, is one step for the student.
        if rides and (rides[-1]["mode"], rides[-1]["service_id"]) == (leg["mode"], leg["service_id"]):
            rides[-1] = dict(leg, from_id=rides[-1]["from_id"], stops=rides[-1]["stops"] + 1)
        else:
            rides.append(dict(leg, stops=1))
    def stop_name(place, stop):
        # Jalan Amal and the Cluster have several stops, so name the one nearest the walk.
        return f"{place_name(place)} ({stop})" if stop and stop != place_name(place) else place_name(place)

    lines = [say("weekday_only", language)] if not_today else []
    for before, ride, after in zip([{}] + rides, rides, rides[1:] + [{}]):
        if ride["mode"] == "bus":
            # Name every direct bus, unless it goes much further round.
            names = buses_for(ride["from_id"], ride["to_id"], day, ride["stops"] + 1) or [ride["service_id"]]
            lines.append(say("official_bus", language).format(
                service=say("or", language).join(names),
                from_=stop_name(ride["from_id"], before.get("to_stop")),
                to=stop_name(ride["to_id"], after.get("from_stop"))))
        else:
            lines.append(say("route_walk" if ride["measured"] else "official_walk", language).format(
                to=stop_name(ride["to_id"], ride["to_stop"] if after else None), minutes=ride["minutes"]))
    first_ride = next((ride for ride in rides if ride["mode"] == "bus"), None)
    if first_ride:
        if not not_today:
            trip = (first_ride["from_id"], first_ride["to_id"])
            reach_stop = now + timedelta(minutes=rides[0]["minutes"] if rides[0]["mode"] == "walk" else 0)
            if reach_stop.date() != now.date():
                reach_stop = now
            terminal, times = next_buses(*trip, reach_stop, first_ride["stops"] + 1)
            first = first_bus(*trip, first_ride["stops"] + 1)
            if times:
                lines.append(say("next_bus", language).format(place=place_name(terminal), times=", ".join(times)))
            elif first:
                lines.append(say("no_more_buses", language).format(place=place_name(first[1]), times=first[0]))
        lines.append(say("bus_note", language))
    sources = [MAP_SOURCE] if first_ride else []
    if any(ride["measured"] for ride in rides):
        sources.append(WALK_SOURCE)
    return dict(_without_evidence("answered", "bus_note", language), answer="\n".join(lines),
                knowledge_status="official" if first_ride else None, sources=sources + maps,
                route=_public_route(route))


BUS_LETTER = re.compile(r"(?:\b(?:bus|bas)|巴士|班车)\s?([a-h])\s?\d?(?![a-z0-9])")
BUS_TIME = re.compile(r"\b(?:when|time|times|timetable|schedule|next|first|last|leave|leaves|pukul|bila|jadual|jadwal|jam|kapan)\b|几点|时间|时刻|下一班")


def _bus_times(text, language):
    """Answer "when is the next Bus C?" from the timetable, or return None."""
    query = text.casefold()
    letter = BUS_LETTER.search(query)
    if not letter or not BUS_TIME.search(query):
        return None
    letter = letter[1].upper()
    ends = bus_departures(letter, malaysia_now())
    lines = [f"Bus {letter}"] + [
        say("next_bus", language).format(place=place_name(place), times=", ".join(times)) for place, times in ends]
    if not ends:
        lines = [f"Bus {letter}", say("no_buses_today", language)]
    return dict(_without_evidence("answered", "bus_note", language),
                answer="\n".join([*lines, say("bus_note", language)]),
                knowledge_status="official", sources=[MAP_SOURCE])


def _public_route(route):
    return dict(route, legs=[{k: leg[k] for k in ("from_id", "to_id", "mode", "service_id")} for leg in route["legs"]])


def _sample_route_answer(origin, destination, language):
    """The A to E example from the design document."""
    route = plan_route(origin, destination, demo=True)
    label = say("demo_label", language)
    if route["status"] == "no_route":
        reply = _without_evidence("fallback", "no_route", language)
        return dict(reply, answer=label + reply["answer"], route=route, knowledge_status="synthetic_demo")
    steps = [say("route_walk" if leg["mode"] == "walk" else "route_bus", language).format(
        to=place_name(leg["to_id"]), service=leg["service_id"], minutes=f"{leg['minutes']:g}")
        for leg in route["legs"]]
    return dict(_without_evidence("answered", "no_route", language), answer=label + "\n".join(steps),
                knowledge_status="synthetic_demo", route=_public_route(route))


def answer_question(text, language="auto", demo_answers=False, store=None):
    """Answer one message. Two questions in one message are answered in turn.

    Returns the P2 response fields. See `_answer_one` for the options.
    """
    options = dict(demo_answers=demo_answers, store=store)
    if not isinstance(text, str) or len(text) > 500:
        return _answer_one(text, language, **options)
    parts = [p.strip() for p in re.split(r"(?<=[?？])|\n", text) if len(re.findall(r"\w", p)) > 3]
    if not 2 <= len(parts) <= 3:
        return _answer_one(text, language, **options)
    replies = [_answer_one(part, language, **options) for part in parts]
    good = [r for r in replies if r["status"] == "answered"]
    if len(good) < 2 or len({r["knowledge_status"] for r in good}) > 1:
        # Keep one clear reply instead of mixing real, sample and missing answers.
        return good[0] if good else _answer_one(text, language, **options)
    sources = [s for r in good for s in r["sources"]]
    return dict(
        good[0],
        answer="\n\n".join(dict.fromkeys(r["answer"] for r in good)),
        sources=[s for i, s in enumerate(sources) if s not in sources[:i]],
        route=next((r["route"] for r in good if r["route"]), None),
    )


def _answer_one(text, language="auto", demo_answers=False, store=None):
    """Return the P2 response fields for a student question.

    Replies use the detected language, or the chosen one when `language` is set.
    With a `store`, approved student tips can answer, and unanswered campus
    questions are saved for review. Approved staff documents answer too. With
    `demo_answers=True`, labelled sample answers fill gaps; their
    `knowledge_status` is "synthetic_demo". Leave it off for real students.
    """
    if isinstance(text, str):
        text = correct(text)
    reply = _answer_question(text, language, FaqService(demo_answers=demo_answers))
    if store is None or not isinstance(text, str):
        return reply
    # An approved upload fills a gap, or replaces a saved answer when it matches the question closely.
    checked = reply["knowledge_status"] == "official"
    passage = None if reply["route"] else store.find_document(text, strict=checked or reply["status"] == "clarify")
    if passage:
        return dict(
            _without_evidence("answered", "doc_label", reply["reply_language"]),
            answer=say("doc_label", reply["reply_language"]) + passage["text"],
            knowledge_status="official",
            sources=[{"title": passage["title"], "url": None, "checked_at": passage["checked_at"]}],
        )
    if reply["status"] == "clarify" or checked:
        return reply

    understood = understand(text, language)
    if understood["intent"] == "unsupported":
        return reply
    record = store.find_community(understood, text)
    if record:
        return dict(
            reply,
            status="answered",
            answer=say("community_label", reply["reply_language"]) + record["answer"],
            knowledge_status="community_approved",
            route=None,
            sources=[{"title": record["title"], "url": record["source_url"], "checked_at": record["checked_at"]}],
        )
    if reply["status"] == "fallback":
        # A storage problem must never block the reply; the ID stays null if nothing was saved.
        return dict(reply, gap_task_id=store.try_save_gap(text, understood))
    return reply


def answer_follow_up(previous, text, language="auto", **options):
    """Use a bare place name to complete the route question asked just before it."""
    before = understand(previous, language)
    normalised = understand(text)["normalised_text"]
    places = set(PLACE_ID.findall(normalised))
    only_place = not FILLER.sub(" ", PLACE_ID.sub(" ", normalised)).strip()
    missing_one = before["intent"] == "route" and bool(before["origin_id"]) != bool(before["destination_id"])
    if missing_one and len(places) == 1 and only_place:
        place = places.pop()
        origin = before["origin_id"] or place
        destination = before["destination_id"] or place
        return answer_question(f"How do I go from {origin} to {destination}", before["reply_language"], **options)
    return answer_question(text, language, **options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument(
        "--language", choices=("auto", "en", "ms", "zh", "id"), default="auto"
    )
    parser.add_argument("--demo-answers", action="store_true", help="Also use labelled sample answers.")
    args = parser.parse_args()
    print(json.dumps(answer_question(args.question, args.language, args.demo_answers), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
