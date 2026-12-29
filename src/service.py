"""Shared entry point for UTM Buddy's chat UI and terminal demo."""

import argparse
import json
import re
from datetime import datetime, time, timedelta
from functools import partial

from src import campus
from src.faq import FaqService
from src.forum import find_suggestion
from src.people import about_people, unknown_person
from src.replies import say
from src.routing import (
    MAP_SOURCE, WALK_SOURCE, bus_departures, bus_stop, malaysia_now, maps_link, place_link, place_name, plan_route,
)
from src.slang import feeling, is_greeting, is_thanks, tidy
from src.trips import NOTES, breaks, find_trip, same_ride, shortcut_walks, walk_minutes
from src.understanding import SUPPORTED_LANGUAGES, understand


GREETING = re.compile(r"(?:hi|hey|hello|hai|halo|salam|assalamualaikum|good (?:morning|afternoon|evening)|你好|您好)(?: buddy| utm buddy| there)?[!.\s！。]*")
PLACE_ID = re.compile(r"\b(?:PLACE|DEMO)_[A-Z0-9_]+\b")
# Signs that a message with strong feelings also asks something.
ASKS = re.compile(r"[?？]|\b(?:where|how|when|which|who|what|mana|dimana|gimana|bagaimana|bila|kapan|berapa|siapa|boleh|bisa|can i|need)\b|怎么|哪|几|什么|吗|谁", re.IGNORECASE)
LOCAL_HELLO = re.compile(r"kasih|macih|maacih|salam|askum|selamat|\bweh\b", re.IGNORECASE)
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


def _official(found, language):
    return dict(_without_evidence("answered", "hello", language), answer=found["answer"], sources=found["sources"],
                knowledge_status="official")


def _answer_question(text, language, faq, shortcuts=()):
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        reply_language = language if language in SUPPORTED_LANGUAGES else "en"
        return _without_evidence("clarify", "invalid", reply_language)

    understood = understand(text, language)
    if GREETING.fullmatch(text.strip().casefold()):
        return _without_evidence("answered", "hello", understood["reply_language"])
    language = understood["reply_language"]
    now = malaysia_now()
    urgent = campus.urgent_help(text, now, language)
    if urgent:
        return _official(urgent, language)
    office = campus.office_at(understood["destination_id"], text)
    if not understood["destination_id"]:
        # "How do I get to UTMXCITE?" names an office. The planner knows its building.
        rewritten = campus.use_known_place(text)
        again = understand(rewritten, language) if rewritten != text else understood
        if again["destination_id"] and (understood["intent"] == "route" or again["origin_id"]):
            understood = dict(again, reply_language=language)
            office = campus.office_named(text)
    if not (understood["origin_id"] or understood["destination_id"]):
        times = _bus_times(text, understood["reply_language"])
        if times:
            return times
        found = campus.answer_first(text, now, language, about_people(text, language) if understood["place_id"] in (None, "PLACE_FC") else None)
        if found:
            return _official(found, language)
    if understood["intent"] == "route":
        origin = understood["origin_id"]
        destination = understood["destination_id"]
        reply_language = understood["reply_language"]
        if destination and not origin:
            reply = _without_evidence("clarify", "ask_origin", reply_language)
            if office and not campus.is_open(office, now):
                # Say so now, before the student plans the trip.
                reply["answer"] = campus.status_line(office, now, reply_language) + "\n" + reply["answer"]
            return reply
        if origin and not destination:
            office = campus.office_named(text)
            if office:
                # The office is known but not on the route map, so say where it is instead of asking again.
                return _official(campus.where_is(office, now, reply_language), reply_language)
            return _without_evidence("clarify", "ask_destination", reply_language)
        if not origin and not destination:
            # "I have a fever, where do I go?" sounds like a trip, but it needs the right office.
            found = campus.problem_help(text, now, language)
            if found:
                return _official(found, language)
            return _without_evidence("clarify", "ask_both", reply_language)
        if understood["clarification_needed"]:
            return _without_evidence("clarify", "confirm_route", reply_language)
        return _route_answer(origin, destination, reply_language, faq.demo_answers, shortcuts, office)

    reply = faq._answer(text, understood)
    if reply["knowledge_status"] == "official":
        office = campus.office_for_record(reply.pop("record_id", None))
        return dict(reply, answer=reply["answer"] + "\n" + campus.status_line(office, now, language)) if office else reply
    found = campus.office_hours(text, now, language) or campus.problem_help(text, now, language)
    if found:
        return _official(found, language)
    if unknown_person(text) and reply["status"] == "fallback":
        return dict(reply, answer=say("people_unknown", language))
    link = place_link(understood["place_id"])
    if reply["status"] == "fallback" and understood["intent"] == "place" and link:
        return dict(reply, status="answered",
                    answer=say("find_place", language).format(place=place_name(understood["place_id"])),
                    sources=[{"title": "Google Maps", "url": link, "checked_at": None}])
    return reply


def _clock(minutes):
    return f"{minutes // 60 % 24:02}:{minutes % 60:02}"


def _stop_name(place, stop=None):
    """Students say KTR, not Kolej Tun Razak. Some places also have several stops, so name the one to use."""
    college = re.fullmatch(r"Kolej .*\((\w+)\)", place_name(place))
    name = college[1] if college else place_name(place)
    return f"{name} ({stop})" if stop and stop not in name else name


def _trip_lines(steps, destination, weekday, language, short=False):
    """One sentence for each thing the student does."""
    def text(key, **values):
        return say(key, language).format(**values)

    lines = []
    if steps[0]["mode"] == "bus":
        note = NOTES["stops"].get(steps[0]["from"])
        other_side = steps[0]["to"] in NOTES["not_towards"].get(steps[0]["from"], ())
        if note and not other_side and steps[0]["from"] not in NOTES["stop_from"] and not short:
            lines.append(note[language])
    for number, step in enumerate(steps):
        last = number == len(steps) - 1
        if step["mode"] == "bus":
            bus = say("or", language).join(same_ride(step, weekday)[0])
            if short:
                lines.append(text("trip_bus_short", bus=bus, time=_clock(step["board"])))
            elif step["terminal"] == step["from"] in NOTES["terminal_stop"]:
                terminal = _stop_name(step["terminal"], NOTES["terminal_stop"][step["terminal"]])
                lines.append(text("trip_bus_after", bus=bus, terminal=terminal, start=_clock(step["left"])))
            elif step["terminal"] == step["from"]:
                lines.append(text("trip_bus_here", bus=bus, time=_clock(step["board"])))
            else:
                lines.append(text("trip_bus", bus=bus, terminal=_stop_name(step["terminal"]),
                                  start=_clock(step["left"]), time=_clock(step["board"])))
            stop = None if last else steps[number + 1].get("from_stop")
            lines.append(text("trip_ride", minutes=max(1, step["minutes"]), place=_stop_name(step["to"], stop)))
        elif last:
            key = "trip_uphill" if [step["from"], step["to"]] in NOTES["uphill"] else "route_walk"
            lines.append(text(key, to=place_name(destination), minutes=step["minutes"]))
        else:
            lines.append(text("trip_walk_stop", place=_stop_name(step["to"], step["to_stop"]), minutes=step["minutes"]))
            if steps[number + 1]["mode"] == "walk":
                lines[-1] = text("route_walk", to=_stop_name(step["to"]), minutes=step["minutes"])
            elif step["from"] in NOTES["stop_from"].get(step["to"], ()) and not short:
                lines[-1] += ("" if language == "zh" else " ") + NOTES["stops"][step["to"]][language]
        if step.get("tip"):
            lines[-1] += ("" if language == "zh" else " ") + text("trip_tip", how=step["tip"])
    return lines + [text("trip_arrive", time=_clock(steps[-1]["arrive"]))]


def _break_lines(ride, weekday, language):
    names, times = same_ride(ride, weekday)
    gaps = breaks(times)
    if not 1 <= len(gaps) <= 3:
        return []
    return [say("trip_breaks", language).format(
        bus=say("or", language).join(names), place=_stop_name(ride["from"]),
        gaps=say("and", language).join(f"{_clock(a)}–{_clock(b)}" for a, b in gaps))]


def _route_answer(origin, destination, language, demo, shortcuts=(), office=None):
    """Directions that follow the clock, from UTM Fleet's timetable and measured walks."""
    link = maps_link(origin, destination)
    maps = [{"title": "Google Maps", "url": link, "checked_at": None}] if link else []
    start, end = bus_stop(origin), bus_stop(destination)
    if demo and not start.startswith("PLACE_"):
        return _sample_route_answer(origin, destination, language)
    now = malaysia_now()
    minute, weekday = now.hour * 60 + now.minute, now.weekday()
    known = shortcut_walks(shortcuts)
    today = trip_day = now.date()
    no_bus = campus.no_bus_reason(today, language)
    find_trip_here = partial(find_trip, shortcuts=known, without="ABCDEFGH" if no_bus else ())
    on_foot = walk_minutes(start, end, known)
    steps = find_trip_here(start, end, minute, weekday) if start != end else None
    walk_only = bool(steps) and all(step["mode"] == "walk" for step in steps)
    if walk_only:
        on_foot = sum(step["minutes"] for step in steps)
    wait_for = find_trip_here(start, end, minute, weekday, by_bus=True, longest_walk=on_foot // 2) if walk_only and on_foot > 15 else None
    # With no bus left today, show the first one on the next bus day instead of a very long walk.
    later = start != end and (not steps or (walk_only and on_foot > 20 and not wait_for))
    if later:
        bus_day = campus.next_bus_day(today)
        again = bus_day and find_trip(start, end, 6 * 60 + 30, bus_day.weekday(), by_bus=True, shortcuts=known)
        if again:
            steps, weekday, trip_day = again, bus_day.weekday(), bus_day
        else:
            later = False
    if not steps:
        reply = _without_evidence("answered" if maps else "fallback", "use_maps" if maps else "no_route", language)
        extra = [say("no_bus_today", language).format(reason=no_bus)] if no_bus else []
        if office:
            extra += campus.contact_and_status(office, now, language)
        reply["answer"] = "\n".join([reply["answer"], *extra])
        return dict(reply, sources=([campus.source(office)] if office else []) + maps, route={
            "status": "no_route", "legs": [], "transfer_count": 0, "cost_basis": "estimated_minutes"})

    arrival_time = datetime.combine(trip_day, time()) + timedelta(minutes=steps[-1]["arrive"])
    open_line = [campus.status_line(office, arrival_time, language, arriving=True)] if office else []
    # The calendar covers this year, so the general warning is only needed for dates outside it.
    note = [] if campus.calendar_known(trip_day) else [say("bus_note", language)]
    rides = [step for step in steps if step["mode"] == "bus"]
    walks = [step for step in steps if step["mode"] == "walk"]
    if not rides:
        lines = _trip_lines(steps, destination, weekday, language)[:-1] + open_line
        if no_bus:
            lines.insert(0, say("no_bus_today", language).format(reason=no_bus))
        if wait_for:
            ride = next(step for step in wait_for if step["mode"] == "bus")
            lines = [say("trip_walk_now", language).format(now=_clock(minute), time=_clock(ride["board"])),
                     *lines[:len(lines) - len(open_line)], say("trip_arrive", language).format(time=_clock(steps[-1]["arrive"])), *open_line, "",
                     say("trip_wait", language) + ("" if language == "zh" else " ").join(
                         _trip_lines(wait_for, destination, weekday, language, short=True)),
                     *_break_lines(ride, weekday, language), *note]
            rides = [ride]
    else:
        first = rides[0]
        stop = steps[0].get("to_stop") if steps[0]["mode"] == "walk" else None
        by = {"place": _stop_name(first["from"], stop), "by": _clock(first["board"] - 1)}
        if later:
            first_line = say("trip_next_day", language)
            if no_bus or trip_day != today + timedelta(days=1):
                first_line = (say("no_bus_today", language).format(reason=no_bus) if no_bus else say("trip_none_today", language)) + (
                    " " + say("trip_next_bus_day", language).format(day=campus.day_text(trip_day, language, today)))
            lines = [first_line + " " + say("trip_be_at", language).format(**by)]
        else:
            lines = [say("trip_now", language).format(now=_clock(minute), **by)]
        *actions, arrival = _trip_lines(steps, destination, weekday, language)
        lines += [f"{n}. {line}" for n, line in enumerate(actions, 1)] + [arrival, *open_line]
        extra = _break_lines(first, weekday, language)
        used = {name[4] for ride in rides for name in same_ride(ride, weekday)[0]}
        other = None if later or no_bus else find_trip_here(start, end, minute, weekday, without=used)
        def feet(trip):
            return sum(step["minutes"] for step in trip if step["mode"] == "walk")

        # Worth a mention only if it is quicker, or nearly as quick without much more walking.
        if (other and len(other) <= 3 and any(step["mode"] == "bus" for step in other)
                and (other[-1]["arrive"] < steps[-1]["arrive"]
                     or other[-1]["arrive"] <= steps[-1]["arrive"] + 15 and feet(other) <= feet(steps) + 6)):
            extra.append(say("trip_other", language)
                         + ("" if language == "zh" else " ").join(_trip_lines(other, destination, weekday, language, short=True)))
            walks += [step for step in other if step["mode"] == "walk"]
        if on_foot:
            extra.append(say("trip_walk_all", language).format(minutes=on_foot))
        extra += note
        lines += ["", *extra] if extra else []
    sources = ([MAP_SOURCE] if rides else []) + ([WALK_SOURCE] if on_foot and not walk_only or any("tip" not in step for step in walks) else [])
    from_students = any("tip" in step for step in walks)
    if from_students:
        sources.append({"title": "Student shortcut, checked by other students", "url": None,
                        "checked_at": max(tip["checked_at"] for tip in shortcuts)})
    return dict(_without_evidence("answered", "bus_note", language), answer="\n".join(lines),
                knowledge_status="official" if rides else "community_approved" if from_students else None,
                sources=sources + ([campus.source(office)] if office else []) + maps,
                route={"status": "ok", "transfer_count": max(0, sum(step["mode"] == "bus" for step in steps) - 1), "cost_basis": "estimated_minutes",
                       "legs": [{"from_id": step["from"], "to_id": step["to"], "mode": step["mode"],
                                 "service_id": step.get("service")} for step in steps]})


BUS_LETTER = re.compile(r"(?:\b(?:bus|bas)|巴士|班车)\s?([a-h])\s?\d?(?![a-z0-9])")
BUS_TIME = re.compile(r"\b(?:when|time|times|timetable|schedule|next|first|last|leave|leaves|pukul|bila|jadual|jadwal|jam|kapan)\b|几点|时间|时刻|下一班")


def _bus_times(text, language):
    """Answer "when is the next Bus C?" from the timetable, or return None."""
    query = text.casefold()
    letter = BUS_LETTER.search(query)
    if not letter or not BUS_TIME.search(query):
        return None
    letter, now = letter[1].upper(), malaysia_now()
    no_bus = campus.no_bus_reason(now.date(), language)
    ends = [] if no_bus else bus_departures(letter, now)
    lines = [f"Bus {letter}"] + [
        say("next_bus", language).format(place=place_name(place), times=", ".join(times)) for place, times in ends]
    if not ends:
        lines = [f"Bus {letter}", say("no_bus_today", language).format(reason=no_bus) if no_bus else say("no_buses_today", language)]
    if not campus.calendar_known(now.date()):
        lines.append(say("bus_note", language))
    return dict(_without_evidence("answered", "bus_note", language),
                answer="\n".join(lines),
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
    if not isinstance(text, str) or len(text) > 500:
        return _answer_in_full_words(text, language, demo_answers, store)
    said, text = text, tidy(text)
    if is_thanks(said) or is_greeting(said) or is_greeting(text):
        words = understand(text, language)["reply_language"]
        if language == "auto" and LOCAL_HELLO.search(said):
            words = "ms"
        return _without_evidence("answered", "welcome" if is_thanks(said) else "hello", words)
    mood = feeling(said)
    if mood and not ASKS.search(text):
        # Nothing to look up, only a feeling. Never send that to other students.
        plain = _answer_question(text or said, language, FaqService(demo_answers=demo_answers))
        if plain["status"] != "answered":
            words = understand(f"{said} {text}", language)["reply_language"]
            return _without_evidence("answered", "vent", words) if mood == "angry" else _official(
                campus.feelings_help(malaysia_now(), words), words)
    reply = _answer_in_full_words(text or said, language, demo_answers, store)
    words = reply["reply_language"]
    marked = reply["knowledge_status"] in ("synthetic_demo", "community_approved") or reply["answer"].startswith(
        (say("suggestion_label", words), say("doc_label", words)))
    if mood and not marked and not campus.is_sensitive(text):
        ease = say("ease_angry" if mood == "angry" else "ease_sad", words)
        reply = dict(reply, answer=ease + "\n" + reply["answer"])
    return reply


def _answer_in_full_words(text, language, demo_answers, store):
    reply = _answer_question(text, language, FaqService(demo_answers=demo_answers),
                             store.shortcuts() if store else ())
    if store is None or not isinstance(text, str):
        return reply
    if reply["route"] and reply["route"]["status"] == "ok" and reply["knowledge_status"] != "synthetic_demo":
        # A real route stands. Approved advice for the same trip is added to it, clearly marked.
        advice = store.find_community(understand(text, language), text)
        if advice and advice["minutes"] is None:
            reply = dict(reply, answer=reply["answer"] + "\n" + say("trip_tip", reply["reply_language"]).format(how=advice["answer"]),
                         sources=reply["sources"] + [{"title": advice["title"], "url": advice["source_url"],
                                                      "checked_at": advice["checked_at"]}])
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
    understood = understand(text, language)
    if reply["route"] or understood["intent"] in ("route", "unsupported") and reply["status"] != "fallback":
        return reply
    suggestion = find_suggestion(store, understood, text)
    words = reply["reply_language"]
    if checked:
        # The official answer stays first. Student experience is added below it, clearly marked.
        return _suggest(reply, suggestion, reply["answer"] + "\n\n") if suggestion and suggestion["strong"] else reply
    if reply["status"] == "clarify":
        return _suggest(reply, suggestion) if suggestion and suggestion["strong"] else reply
    if understood["intent"] == "unsupported" and not suggestion:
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
    if suggestion and suggestion["strong"]:
        return _suggest(reply, suggestion)
    if reply["status"] == "fallback" and understood["intent"] != "unsupported":
        # A storage problem must never block the reply; the ID stays null if nothing was saved.
        gap = store.try_save_gap(text, understood)
        lines = [reply["answer"]]
        if gap and not campus.is_sensitive(text):
            lines += [say("asked_students", words)]
            if suggestion:
                lines += [say("early_reply", words)]
        lines += [say("meanwhile", words).format(contact=campus.contact_for(text, words))]
        return dict(reply, answer="\n".join(lines), gap_task_id=gap)
    return reply


def _suggest(reply, suggestion, before=""):
    """Add what students agreed on. UTM has not checked it, so the label and the count always show."""
    language = reply["reply_language"]
    return dict(reply, status="answered", answer=before + say("suggestion_label", language) + suggestion["content"],
                knowledge_status=reply["knowledge_status"] if before else None,
                sources=(reply["sources"] if before else []) + [{
                    "title": say("students_agree", language).format(count=suggestion["supporters"]), "url": None,
                    "checked_at": suggestion["date"]}])


def shortcut_question(text, reply, store):
    """What to ask the student after a route answer, or None. It asks about the longest walk still unimproved."""
    route = reply["route"]
    if not route or reply["knowledge_status"] == "synthetic_demo":
        return None
    language = reply["reply_language"]
    if route["legs"]:
        origin, destination = route["legs"][0]["from_id"], route["legs"][-1]["to_id"]
    else:
        understood = understand(tidy(text), language)
        origin, destination = (bus_stop(understood[key]) for key in ("origin_id", "destination_id"))
        if not origin or not destination or origin == destination:
            return None
    known = {frozenset((tip["from_id"], tip["to_id"])) for tip in store.shortcuts()}
    walks = [(walk_minutes(leg["from_id"], leg["to_id"]) or 0, leg["from_id"], leg["to_id"]) for leg in route["legs"]
             if leg["mode"] == "walk" and frozenset((leg["from_id"], leg["to_id"])) not in known]
    minutes, a, b = max(walks, default=(0, None, None))
    if minutes >= 6:
        return {"from_id": a, "to_id": b, "question": say("ask_quicker_walk", language).format(
            a=_stop_name(a), b=_stop_name(b))}
    return {"from_id": origin, "to_id": destination, "question": say("ask_quicker_trip", language)}


def answer_follow_up(previous, text, language="auto", **options):
    """Use a bare place name to complete the route question asked just before it."""
    before = understand(tidy(previous), language)
    normalised = understand(tidy(text))["normalised_text"]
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
