"""Answer questions about Faculty of Computing lecturers.

data/people.json holds only work details that UTM publishes on its staff list
and on UTM Scholar. Nothing comes from LinkedIn or other social media.
"""

import json
import re
from pathlib import Path

from src.replies import say

_DATA = json.loads((Path(__file__).resolve().parents[1] / "data" / "people.json").read_text(encoding="utf-8"))
PEOPLE = _DATA["people"]
SCHOLAR = "https://utmscholar.utm.my/researcher/"
_TITLES = {"prof", "professor", "dr", "ts", "assoc", "associate", "madam", "mdm", "puan", "encik", "sir", "miss", "ms", "mr", "mrs",
           "lecturer", "pensyarah", "dosen", "doctor"}
_SKIP = _TITLES | {"bin", "binti", "bt", "a", "p", "of", "ks", "al"}
# Very common names never identify one person by themselves.
_COMMON = {"mohd", "muhammad", "mohamad", "mohamed", "nor", "noor", "nur", "siti", "ahmad", "abdul", "abdullah", "wan", "abd", "ali", "md"}
_ASKING = re.compile(r"\b(?:who|about|email|e-mail|contact|find|office|research|projects?|history|background|profile|phd|studied|study|tell|"
                     r"siapa|tentang|e-?mel|hubungi|kajian|projek|penelitian|proyek|latar)\b|谁|邮箱|研究|项目|介绍|背景|联系")
_WHO = re.compile(r"\b(?:who|which|any|find|recommend|suggest|lecturers?|professors?|prof|supervisors?|sv|experts?|siapa|pensyarah|dosen|penyelia|"
                  r"pembimbing|pakar)\b|谁|哪位|哪个|教授|老师|导师")
_FIELD = re.compile(r"\b(?:research(?:es|ers?)?|supervis\w*|sv|expert\w*|works? on|working on|speciali[sz]\w*|teach\w*|fyp|psm|final year project|"
                    r"thesis|knows?|does|do|kaji\w*|penyeli\w*|pakar|mengajar|ajar|tesis|skripsi|pembimbing|meneliti|bidang)\b|研究|导师|专家|教|论文|毕业设计")
_TOPICS = {
    r"\b(?:ai|artificial intelligence|kecerdasan buatan)\b|人工智能": "artificial intelligence|machine learning",
    r"\b(?:ml|machine learning|pembelajaran mesin)\b|机器学习": "machine learning",
    r"\b(?:deep learning|neural networks?)\b|深度学习": "deep learning|neural network",
    r"\b(?:nlp|natural language|language processing|chatbots?|sentiment)\b|自然语言": "natural language|sentiment|chatbot|language model",
    r"\b(?:computer vision|image processing|vision|images?)\b|图像|视觉": "image|vision|visuali",
    r"\b(?:cyber ?security|security|malware|privacy|hacking|forensics?|keselamatan siber|keamanan siber)\b|网络安全": "security|malware|privacy|forensic|phishing|authentication",
    r"\b(?:iot|internet of things|networks?|networking|wireless|rangkaian|jaringan)\b|物联网|网络": "iot|network|wireless",
    r"\b(?:vr|ar|xr|virtual reality|augmented reality|metaverse|holograms?)\b|虚拟现实": "virtual reality|extended reality|augmented|hologra|xr",
    r"\b(?:games?|gaming|permainan)\b|游戏": "game|gamif",
    r"\b(?:bioinformatics?|genes?|bioinformatik)\b|生物信息": "bioinformatic|gene ",
    r"\b(?:big data|data (?:science|analytics?|mining)|analytics?|sains data)\b|数据": "data analytic|big data|data mining|data science|predictive",
    r"\b(?:software (?:engineering|testing)|testing|kejuruteraan perisian|rekayasa perangkat lunak)\b|软件": "software",
    r"\b(?:hci|ux|ui|user experience|usability)\b|人机": "human computer|user experience|usability",
    r"\b(?:information systems?|sistem maklumat|sistem informasi)\b|信息系统": "information system",
    r"\b(?:cloud|cloud computing)\b|云计算": "cloud",
    r"\b(?:blockchain)\b|区块链": "blockchain",
    r"\b(?:robots?|robotics?|robotik)\b|机器人": "robot",
}
_POSTS = (
    (re.compile(r"\bdeputy dean\b|timbalan dekan|wakil dekan|副院长"), lambda p: "Deputy Dean" in p.get("post", "")),
    (re.compile(r"\bdean\b|\bdekan\b|院长"), lambda p: p.get("post") == "Dean"),
    (re.compile(r"\b(?:heads? of (?:the )?departments?|hods?|ketua jabatan|kepala (?:departemen|jurusan))\b|系主任"),
     lambda p: "Head of" in p.get("post", "")),
)
_NOT_A_PERSON = re.compile(r"\b(?:college|kolej|food|eat|cafe|cafeteria|makan|hostel|asrama)\b|宿舍|食堂|吃")
_OTHER_FACULTY = re.compile(r"\b(?:faculty|fakulti|fakultas|school) (?:of )?(?!of |comput|komput|pengkomput|kami|saya|office|here|my )(?=[a-z])|\b(?:civil|mechanical|electrical|chemical|built environment|management|science faculty)\b")


def _words(text):
    text = re.sub(r"[’']", "", text.casefold())
    return re.findall(r"[a-z]+", text)


_NAMES = [(person, [w for w in _words(person["name"]) if w not in _SKIP]) for person in PEOPLE]


def name_words():
    """Every word in a staff name, so the typo fixer never changes a name."""
    return {word for person in PEOPLE for word in _words(person["name"])} | _TITLES


def _named(text):
    """People whose name is in the message, best match first."""
    words = _words(text)
    spoken = set(words)
    titled = any(word in _TITLES for word in words)
    ranked = []
    for person, name in _NAMES:
        hits = [word for word in name if word in spoken]
        special = [word for word in hits if word not in _COMMON]
        if len(hits) >= 2 and special or titled and any(
                word in name and word not in _COMMON - {"ali", "wan"} and before in _TITLES for before, word in zip(words, words[1:])):
            # Early names matter more: "Dr Ismail" means Ismail Fauzi, not Ajune Wanis binti Ismail.
            ranked.append((len(hits), -min(name.index(word) for word in hits), person))
    if not ranked:
        return []
    best = max(rank[:2] for rank in ranked)
    return [person for *rank, person in ranked if tuple(rank) == best]


def _link(person):
    return {"title": f"UTM Scholar: {person['name']}", "url": SCHOLAR + person["profile"], "checked_at": _DATA["checked_at"]}


_STAFF_LIST = {"title": "Faculty of Computing staff", "url": _DATA["source_url"], "checked_at": _DATA["checked_at"]}


def _profile(person, language):
    job = ", ".join(filter(None, (
        person.get("role"), person.get("post"), say("department", language).format(name=person["department"]))))
    lines = [person["name"], job]
    for key, value in (
        ("person_group", person.get("group")),
        ("person_topics", ", ".join(person.get("topics", [])[:4])),
        ("person_phd", person.get("phd") and f"{person['phd'][0]} ({person['phd'][1]})"),
    ):
        if value:
            lines.append(say(key, language) + value)
    if person.get("projects"):
        lines.append(say("person_projects", language))
        lines += [f"• {name if len(name) <= 120 else name[:117].rsplit(' ', 1)[0] + '…'} ({start}" + (f"–{end})" if end and end != start else ")") for name, start, end in person["projects"]]
    email = person.get("email")
    lines.append(say("person_email", language) + email if email else say("person_no_email", language))
    return {"answer": "\n".join(lines), "sources": [_STAFF_LIST] + ([_link(person)] if "profile" in person else [])}


def _short(person):
    return f"• {person['name']}" + (f": {person['email']}" if person.get("email") else "")


def _holder(person):
    return f"• {person['name']}, {person['post']}: {person['post_email']}"


def _by_topic(query):
    """Lecturers whose research areas or projects mention a field in the message."""
    field = next((wanted for asked, wanted in _TOPICS.items() if re.search(asked, query)), None)
    if not field:
        return []
    wanted = re.compile(rf"\b(?:{field})", re.I)
    ranked = []
    for number, person in enumerate(PEOPLE):
        score = 2 * sum(bool(wanted.search(t)) for t in person.get("topics", [])) + sum(
            bool(wanted.search(project[0])) for project in person.get("projects", []))
        if score and person.get("email"):
            ranked.append((-score, number, person))
    return [person for *_, person in sorted(ranked, key=lambda r: r[:2])[:4]]


def about_people(text, language):
    """Return {"answer", "sources"} for a question about a lecturer, or None."""
    query = re.sub(r"\s+", " ", text.casefold().replace("’", "'")).strip()
    if _NOT_A_PERSON.search(query):
        return None
    found = _named(query)
    if found and len(found) == 1:
        return _profile(found[0], language)
    if found:
        return {"answer": "\n".join([say("people_which", language), *map(_short, found[:5])]), "sources": [_STAFF_LIST]}
    if _OTHER_FACULTY.search(query):
        return None
    for asked, holds in _POSTS:
        if asked.search(query):
            holders = [person for person in PEOPLE if holds(person)]
            return {"answer": "\n".join([say("people_posts", language), *map(_holder, holders)]), "sources": [_STAFF_LIST]}
    if _WHO.search(query) and _FIELD.search(query):
        experts = _by_topic(query)
        if experts:
            return {"answer": "\n".join([say("people_topic", language), *map(_short, experts), say("people_topic_note", language)]),
                    "sources": [_link(person) for person in experts if "profile" in person][:3] + [_STAFF_LIST]}
    return None


def unknown_person(text):
    """True when the message names a titled person who is not on our list."""
    return bool(re.search(r"\b(?:prof(?:essor)?|dr)\.? [a-z]{3,}", text.casefold()) and _ASKING.search(text.casefold())
                and not re.search(r"tun dr", text.casefold()))
