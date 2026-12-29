"""Opening hours, the right office for a problem, university dates and events.

Facts live in data/campus.json. Each one has the UTM page it came from and the
day it was checked. Offices with no confirmed hours say so instead of guessing.
"""

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from src.replies import say

_DATA = json.loads((Path(__file__).resolve().parents[1] / "data" / "campus.json").read_text(encoding="utf-8"))
OFFICES = _DATA["offices"]
_CALENDAR = _DATA["calendar"]
_LIFE = json.loads((Path(__file__).resolve().parents[1] / "data" / "student_life.json").read_text(encoding="utf-8"))
MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "ms": "Jan Feb Mac Apr Mei Jun Jul Ogo Sep Okt Nov Dis".split(),
    "id": "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split(),
}
DAYS = {
    "en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
    "ms": "Isnin Selasa Rabu Khamis Jumaat Sabtu Ahad".split(),
    "zh": "星期一 星期二 星期三 星期四 星期五 星期六 星期日".split(),
    "id": "Senin Selasa Rabu Kamis Jumat Sabtu Minggu".split(),
}


def _rule(pattern):
    # Match from the start of a Latin word; Chinese has no word gaps.
    return re.compile(rf"(?<![a-z])(?:{pattern})")


_OFFICE_NAMES = {key: _rule(office["match"]) for key, office in OFFICES.items()}
def _topics(rows):
    return [(row, [_rule(p) for p in row["match"]], row["exclude"] and _rule(row["exclude"])) for row in rows]


_HELP = _topics(_DATA["help"])
_STUDY = _topics(_LIFE["topics"])
_POSTGRAD = _rule(r"master'?s?(?![a-z])|ph\.?d|postgrad|doctora|sarjana(?! muda)|pascasiswazah|pascasarjana|硕士|博士|研究生")
_STUDY_WORDS = _rule(r"course|subject|class|exam|lecturer|assignment|credit|semester|degree|faculty|kursus|subjek|kuliah|pensyarah|dosen|tugas|课|考试|作业|学分")
_LOGIN = _rule(r"log ?-?in(?![a-z])|password|sign in|log masuk|kata ?laluan|kata sandi|登录|密码")
_STAND_INS = [(_rule(pattern), place) for pattern, place in _DATA["stand_ins"].items()]
_HOURS = _rule(r"open|clos|(?:office|opening|working|counter) hours?|hours?(?![a-z])|what time|buka|tutup|waktu (?:operasi|pejabat)|"
               r"pukul berapa|jam (?:berapa|buka|operasi|kerja)|几点|开门|关门|开放|办公时间|有开|开(?:了|着)?吗|开不开|关了吗")
_CONTACT = _rule(r"where|contact|phone|call(?![a-z])|number|email|reach|address|di ?mana|hubungi|telefon|nombor|nomor|alamat|"
                 r"在哪|哪里|电话|联系|邮箱|地址")
_OFFICE_WORD = _rule(r"office|pejabat|kantor|counter|办公室")
_EVENTS = _rule(r"events?(?![a-z])|what'?s (?:on|happening)|happening (?:at|in|on|this|next)|programmes? (?:this|next)|"
                r"(?:upcoming|coming) (?:activit|program|talk|workshop|competition)|hackathons?|competitions?|"
                r"acara|aktiviti (?:akan|kampus|minggu|bulan)|kegiatan (?:kampus|minggu|bulan)|活动|比赛")
_STARTUP = _rule(r"start-?ups?|entrepreneur|business|xcite|usahawan|niaga|bisnis|wirausaha|创业|商业")
_WHEN = _rule(r"(?:hari ini|esok|besok|lusa) (?:cuti|libur)|when|what (?:date|day)|dates?(?![a-z])|start|begin|next|until|is (?:today|tomorrow|it|there)|how long|bila|tarikh|"
              r"mula|kapan|tanggal|berikut|seterusnya|adakah|apakah|什么时候|几号|哪天|日期|开始|是不是|下一个|下个")
_TODAY = _rule(r"today|hari ini|今天")
_TOMORROW = _rule(r"tomorrow|esok|besok|明天")
_PERIODS = (
    ("exams", _rule(r"(?:final )?exam|finals(?![a-z])|peperiksaan|ujian akhir|考试")),
    ("revision", _rule(r"revision|study week|ulang ?kaji|minggu tenang|复习")),
    ("holiday", _rule(r"(?:hari ini|esok|besok|lusa) (?:cuti|libur)|public holiday|holidays?(?![a-z])|cuti (?:umum|am)|hari libur|libur nasional|公共假期|假日")),
    ("break", _rule(r"(?:semester|sem|mid-?(?:semester|sem|term)|term) break|break week|cuti (?:pertengahan |akhir )?sem|libur (?:tengah )?semester|放假|学期假|假期")),
    ("lectures", _rule(r"(?:semester|sem|class(?:es)?|lectures?|kuliah|学期|上课)")),
)


def _day(text):
    return date.fromisoformat(text)


def _clock(moment):
    return moment.strftime("%H:%M")


def day_text(day, language, today=None):
    """A short date such as "Monday, 25 Jan". The year shows only when it differs from `today`'s."""
    year = "" if today is None or today.year == day.year else str(day.year)
    if language == "zh":
        return f"{year + '年' if year else ''}{day.month}月{day.day}日（{DAYS['zh'][day.weekday()]}）"
    return f"{DAYS[language][day.weekday()]}, {day.day} {MONTHS[language][day.month - 1]}" + (f" {year}" if year else "")


def _span(start, end, language, today):
    """A date range, short enough to read quickly. The year shows once, and only if it is not this year."""
    if start == end:
        return day_text(start, language, today)
    if language == "zh":
        first, last = (f"{d.month}月{d.day}日" for d in (start, end))
        return (f"{end.year}年" if start.year == end.year != today.year else "") + f"{first} – " + (f"{end.year}年" if start.year != end.year else "") + last
    first, last = (f"{d.day} {MONTHS[language][d.month - 1]}" for d in (start, end))
    return f"{first} – {last}" + (f" {end.year}" if end.year != today.year else "")


def holiday(day):
    """The public holiday on this day in Johor, or None."""
    return next((h["name"] for h in _CALENDAR["holidays"] if _day(h["start"]) <= day <= _day(h["end"])), None)


def semester_break(day):
    """The semester break that covers this day, or None."""
    return next((p for p in _CALENDAR["periods"] if p["kind"] == "break" and _day(p["start"]) <= day <= _day(p["end"])), None)


def calendar_known(day):
    return _day(_CALENDAR["starts"]) <= day <= _day(_CALENDAR["ends"])


def no_bus_reason(day, language):
    """Why no campus bus runs on this day, or None."""
    found = semester_break(day)
    return holiday(day) or (found and found["name"][language])


def next_bus_day(day):
    """The next weekday with buses, looking a few days ahead only."""
    for ahead in range(1, 6):
        later = day + timedelta(days=ahead)
        if later.weekday() < 5 and not no_bus_reason(later, "en"):
            return later
    return None


# Opening hours
def _times(office, day):
    if holiday(day):
        return []
    hours = office.get("break_hours") if semester_break(day) and office.get("break_hours") else office["hours"]
    return [tuple(datetime.combine(day, datetime.strptime(t, "%H:%M").time()) for t in pair)
            for group in hours if day.weekday() in group["days"] for pair in group["times"]]


def opening(office, when):
    """Return (closing time, None) when open, (None, next opening time) when closed, or None when hours are unknown."""
    if not office["hours"]:
        return None
    when = when.replace(tzinfo=None)
    for ahead in range(15):
        for start, end in _times(office, when.date() + timedelta(days=ahead)):
            if start <= when < end:
                return end, None
            if start > when:
                return None, start
    return None, None


def is_open(key, when):
    found = opening(OFFICES[key], when)
    return bool(found and found[0])


def status_line(key, when, language, arriving=False):
    """One sentence: is this office open now, or when the student arrives?"""
    office = OFFICES[key]
    values = {"office": office["name"], "contact": office["contact"]}
    found = opening(office, when)
    if found is None:
        return say("office_unsure", language).format(**values)
    closes, opens = found
    if closes:
        left = int((closes - when.replace(tzinfo=None)).total_seconds() // 60)
        name = "office_open_arrive" if arriving else "office_open"
        if left <= 30:
            name = "office_closing_arrive" if arriving else "office_closing"
        return say(name, language).format(time=_clock(closes), minutes=left, **values)
    if not opens:
        return say("office_unsure", language).format(**values)
    today = when.date()
    ahead = (opens.date() - today).days
    day = say("today", language) if ahead == 0 else say("tomorrow", language) if ahead == 1 else day_text(opens.date(), language, today)
    line = say("office_closed_arrive" if arriving else "office_closed", language).format(day=day, time=_clock(opens), **values)
    reason = holiday(today)
    return (say("holiday_today", language).format(name=reason) + ("" if language == "zh" else " ") if reason else "") + line


def office_at(place_id, text=""):
    """The office students normally mean when they travel to this place."""
    if place_id == "PLACE_N28A" and _OFFICE_WORD.search(_query(text)):
        place_id = "PLACE_FC"  # N28A is also a class building, so check that the student means the office.
    return next((key for key, office in OFFICES.items() if place_id and office["place"] == place_id), None)


def office_named(text):
    query = _query(text)
    return next((key for key, name in _OFFICE_NAMES.items() if name.search(query)), None)


def office_for_record(record_id):
    return _DATA["record_offices"].get(record_id)


def use_known_place(text):
    """Swap an office name for the building it is in, so the route planner can find it."""
    for pattern, place in _STAND_INS:
        text, changed = re.subn(rf"(?i){pattern.pattern}", place, text)
        if changed:
            break
    return text


def source(key):
    office = OFFICES[key]
    return {"title": office["title"], "url": office["url"], "checked_at": office["checked_at"]}


def _contact_line(key, language):
    office = OFFICES[key]
    where = f" ({office['where']})" if office["where"] else ""
    return f"{office['name']}{where}: {office['contact']}"


def _found(lines, sources):
    unique = [s for i, s in enumerate(sources) if s["url"] not in [other["url"] for other in sources[:i]]]
    return {"answer": "\n".join(lines), "sources": unique}


# What students ask
def _query(text):
    return re.sub(r"\s+", " ", text.casefold().replace("’", "'")).strip()


def _topic(query, wanted, today, topics=_HELP):
    for topic, rules, exclude in topics:
        if (wanted(topic) and all(rule.search(query) for rule in rules) and not (exclude and exclude.search(query))
                and not ("until" in topic and today > _day(topic["until"]))):
            return topic
    return None


def _topic_answer(topic, now, language):
    lines = [topic["text"][language]] if topic["text"] else []
    lines += [""] if lines and topic["offices"] else []
    lines += [_contact_line(key, language) for key in topic["offices"]]
    if not topic.get("urgent"):
        lines += [status_line(key, now, language) for key in topic["offices"][:1] if OFFICES[key]["hours"]]
    sources = [_LIFE["sources"][name] for name in topic.get("sources", [])]
    sources += ([topic["source"]] if "source" in topic else []) + [source(key) for key in topic["offices"]]
    if topic.get("events"):
        lines += _event_lines(now, language, topic["events"])
    return _found(lines, sources)


def urgent_help(text, now, language):
    """Safety comes before anything else in the message."""
    topic = _topic(_query(text), lambda t: t.get("urgent"), now.date())
    return topic and _topic_answer(topic, now, language)


def feelings_help(now, language):
    """Kind words and the counselling contact, for a message that only shares a feeling."""
    return _topic_answer(next(row for row, *_ in _HELP if row["id"] == "FEELINGS"), now, language)


def problem_help(text, now, language, first=False):
    """The right office for a problem. `first` limits it to topics that beat a saved answer."""
    topic = _topic(_query(text), lambda t: not t.get("urgent") and (t.get("first") or not first), now.date())
    return topic and _topic_answer(topic, now, language)


def study_help(text, now, language):
    """Rules and how-to answers about student life: credits, exams, projects, internships, hostels.

    Returns (answer, True) when a matching lecturer list would be an even better answer.
    """
    query = _query(text)
    if _LOGIN.search(query):
        return None, False
    # The saved study rules are for bachelor's degrees only.
    postgrad = bool(_POSTGRAD.search(query))
    topic = _topic(query, lambda t: not (postgrad and t.get("ug")), now.date(), _STUDY)
    return (_topic_answer(topic, now, language), bool(topic.get("people"))) if topic else (None, False)


def is_sensitive(text):
    """Safety, health and similar topics never use unchecked student suggestions."""
    query = _query(text)
    return bool(_topic(query, lambda t: t.get("quiet") or t["id"] in ("ILL", "VISA", "SCAM"), date.min))


def office_hours(text, now, language):
    """Answer "is the faculty office open now?" and "where is Academic Management?"."""
    query = _query(text)
    key = office_named(text)
    if not key or not (_HOURS.search(query) or _CONTACT.search(query)):
        return None
    office = OFFICES[key]
    lines = [status_line(key, now, language)]
    if office["hours"]:
        lines += _hour_lines(office, now.date(), language)
    return _found([*lines, _contact_line(key, language)], [source(key)])


def contact_for(text, language):
    """Who to ask while other students are thinking about a question."""
    key = office_named(text) or ("FCUG" if _STUDY_WORDS.search(_query(text)) else "HEP")
    return _contact_line(key, language)


def where_is(key, now, language):
    """Where an office is, for places the route planner cannot reach yet."""
    return _found([say("no_route_to_office", language), *contact_and_status(key, now, language)], [source(key)])


def contact_and_status(key, now, language):
    return [_contact_line(key, language), status_line(key, now, language)]


def _hour_lines(office, today, language):
    hours = office.get("break_hours") if semester_break(today) and office.get("break_hours") else office["hours"]
    lines = []
    for group in hours:
        days, names = group["days"], DAYS[language]
        run = days == list(range(days[0], days[-1] + 1))
        label = names[days[0]] if len(days) == 1 else f"{names[days[0]]} – {names[days[-1]]}" if run else ", ".join(names[d] for d in days)
        lines.append(f"{label}: " + ", ".join("–".join(pair) for pair in group["times"]))
    return lines


def _event_lines(now, language, tag=None):
    today = now.date()
    coming = sorted((e for e in _DATA["events"] if _day(e["end"]) >= today and (not tag or tag in e["tags"])),
                    key=lambda e: (e["start"], e["end"]))
    lines = []
    for event in coming[:4]:
        when = _span(_day(event["start"]), _day(event["end"]), language, today)
        if event["time"]:
            when += ", " + event["time"].replace("-", "–")
        lines.append(f"• {event['title']}\n  {when}\n  " + (event["where"] or say("event_no_place", language)))
    return [say("events_intro", language), *lines] if lines else []


def events(text, now, language):
    query = _query(text)
    if not _EVENTS.search(query):
        return None
    tag = "startup" if _STARTUP.search(query) else None
    lines = _event_lines(now, language, tag)
    chosen = [e for e in _DATA["events"] if _day(e["end"]) >= now.date() and (not tag or tag in e["tags"])]
    source = _DATA["events_source"]
    links = [{"title": e["title"], "url": e["url"], "checked_at": source["checked_at"]} for e in sorted(chosen, key=lambda e: e["start"])[:4]]
    return _found(lines or [say("events_none", language)], links + [source])


def dates(text, now, language):
    """Answer questions about exams, breaks, holidays and lecture dates from the academic calendar."""
    query, today = _query(text), now.date()
    kind = next((kind for kind, rule in _PERIODS if rule.search(query)), None)
    if not kind or not _WHEN.search(query) or not calendar_known(today):
        return None
    if kind == "holiday":
        coming = [(_day(h["start"]), _day(h["end"]), h["name"]) for h in _CALENDAR["holidays"]]
    else:
        coming = [(_day(p["start"]), _day(p["end"]), p["name"][language]) for p in _CALENDAR["periods"] if p["kind"] == kind]
    coming = [item for item in coming if item[1] >= today][:3 if kind == "holiday" else 2]
    if not coming:
        return None
    lines = [f"{name}: {_span(start, end, language, today)}" for start, end, name in coming]
    asked = today + timedelta(days=1) if _TOMORROW.search(query) else today if _TODAY.search(query) else None
    if kind == "holiday" and asked:
        lines.insert(0, say("is_holiday" if holiday(asked) else "not_holiday", language).format(
            day=say("tomorrow" if asked > today else "today", language)))
    elif coming[0][0] <= today:
        lines[0] += f" ({say('now_on', language)})"
    return _found(lines, [_CALENDAR["source"]])


def answer_first(text, now, language, people=None):
    """Questions these facts answer better than a saved answer does. `people` is a lecturer answer, if any."""
    found = events(text, now, language)
    if found:
        return found
    study, lecturer_first = study_help(text, now, language)
    if study and not (lecturer_first and people):
        return study
    return problem_help(text, now, language, first=True) or people or dates(text, now, language)
