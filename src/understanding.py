"""
UTM Buddy - Standard-Library-Only NLP Understanding Module
Shared contract: understand(text, language="auto")

Honest scope & limitations:
- Uses ONLY Python 3 standard library modules (math, re, collections, typing).
  Does NOT use paid APIs, scikit-learn, fastText, or NLLB.
- Evaluation languages: English (en), Malay (ms), Mandarin Chinese (zh), and
  Indonesian (id), plus manual language selection. Does NOT claim universal support.
- All campus aliases, bus identifiers, seed training examples, and phrase bridges are
  explicitly labelled as FIXTURE or FALLBACK so no unverified UTM facts are invented.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from src.intent_model import IntentModel
from src.routing import place_aliases

SUPPORTED_LANGUAGES = {"en", "ms", "zh", "id"}
INTENT_LABELS = ("faq", "place", "route", "food", "unsupported")

CONFIDENCE_THRESHOLD = 0.40
AMBIGUITY_MARGIN = 0.08

# Honest runtime status: zero external models or third-party packages are used.
MODEL_STATUS: Dict[str, str] = {
    "dependencies": "STDLIB_ONLY (no third-party libraries, paid APIs, scikit-learn, fastText, or NLLB)",
    "language_id": "FALLBACK_HEURISTIC (script and keyword rules for en, ms, zh, id)",
    "translation": "FALLBACK_LEXICAL_BRIDGE (small deterministic phrase dictionary)",
    "intent_classifier": "STDLIB_LOGISTIC_REGRESSION (trained on data/intent_training.csv)",
}

# ==============================================================================
# FIXTURE: Seed UTM Campus Place Aliases & Bus Identifiers
# Replace or extend from verified seed records once frozen.
# ==============================================================================
FIXTURE_PLACE_ALIASES: Dict[str, str] = {
    "perpustakaan sultanah zanariah": "PLACE_PSZ",
    "main library": "PLACE_PSZ",
    "library": "PLACE_PSZ",
    "psz": "PLACE_PSZ",
    "图书馆": "PLACE_PSZ",
    "faculty of computing": "PLACE_FC",
    "fakulti komputeran": "PLACE_FC",
    "计算机学院": "PLACE_FC",
    "fc": "PLACE_FC",
    "n28a": "PLACE_N28A",
    "n28": "PLACE_N28",
    "kolej datin seri endon": "PLACE_KDSE",
    "kdse": "PLACE_KDSE",
    "kolej perdana": "PLACE_KP",
    "kp": "PLACE_KP",
    "kolej tun dr ismail": "PLACE_KTDI",
    "ktdi": "PLACE_KTDI",
    "arked meranti": "PLACE_ARKED_MERANTI",
    "arkid meranti": "PLACE_ARKED_MERANTI",
    "meranti": "PLACE_ARKED_MERANTI",
    "arked cengal": "PLACE_ARKED_CENGAL",
    "cengal": "PLACE_ARKED_CENGAL",
    "demo_library": "DEMO_LIBRARY",
}
# Names on UTM's official shuttle map (data/route_links.json).
FIXTURE_PLACE_ALIASES.update(place_aliases())

FIXTURE_BUS_ALIASES: Dict[str, str] = {
    "bus a": "BUS_A",
    "bas a": "BUS_A",
    "bus b": "BUS_B",
    "bas b": "BUS_B",
    "bus c": "BUS_C",
    "bas c": "BUS_C",
    "bus g": "BUS_G",
    "bas g": "BUS_G",
}

# Generic terms that refer to multiple places unless qualified
FIXTURE_AMBIGUOUS_WORDS = {"arked", "kolej", "college", "n28"}

# ==============================================================================
# FIXTURE: Minimal Seed Training Examples for Stdlib TF-IDF Similarity Classifier
# ==============================================================================
FIXTURE_TRAIN_SAMPLES: List[Tuple[str, str]] = [
    # faq
    ("what are the opening hours for PLACE_PSZ", "faq"),
    ("when does PLACE_PSZ open and close", "faq"),
    ("how do i connect to utm wifi", "faq"),
    ("what time does BUS_A start operating", "faq"),
    # place
    ("where is PLACE_FC located", "place"),
    ("location of PLACE_N28 on campus", "place"),
    ("where can i find PLACE_KDSE", "place"),
    ("where is DEMO_LIBRARY", "place"),
    # route
    ("how do i go from PLACE_KDSE to PLACE_FC", "route"),
    ("bus route from PLACE_KP to PLACE_PSZ", "route"),
    ("which bus goes from PLACE_KTDI to PLACE_N28", "route"),
    ("directions from PLACE_PSZ to PLACE_ARKED_MERANTI", "route"),
    # food
    ("where to eat near PLACE_FC", "food"),
    ("food options at PLACE_ARKED_MERANTI", "food"),
    ("halal lunch around PLACE_KDSE", "food"),
    ("cafe inside PLACE_ARKED_CENGAL", "food"),
    # unsupported
    ("check my exam grades and cgpa", "unsupported"),
    ("pay my semester tuition fees", "unsupported"),
    ("reset my utmsmart password", "unsupported"),
    ("what is the weather in london tomorrow", "unsupported"),
]

# ==============================================================================
# FALLBACK: Deterministic Phrase Bridge (Because Neural Translation Is Not Used)
# ==============================================================================
FALLBACK_PHRASE_BRIDGE: Dict[str, str] = {
    "di mana": "where is",
    "dimana": "where is",
    "lokasi": "location",
    "bagaimana": "how",
    "gimana": "how",
    "nak pergi": "how do i go",
    "mau pergi": "how do i go",
    "naik": "take",
    "mau tanya": "ask",
    "dari": "from",
    "ke": "to",
    "bas": "bus",
    "makan": "food",
    "makanan": "food",
    "waktu buka": "opening hours",
    "jam berapa": "what time",
    "buka": "open",
    "从": "from",
    "到": "to",
    "怎么去": "how do i go",
    "巴士": "bus",
    "路线": "route",
    "在哪里": "where is",
    "吃": "food",
}


class StdlibTfidfIntentClassifier:
    """Pure-Python TF-IDF (unigram + bigram) cosine similarity classifier."""

    def __init__(self, samples: List[Tuple[str, str]], temperature: float = 0.25) -> None:
        self.temperature = temperature
        self.docs: List[Tuple[List[str], str]] = [
            (self._tokenize(text), label) for text, label in samples
        ]
        self.idf: Dict[str, float] = {}
        self.doc_vectors: List[Tuple[Dict[str, float], str]] = []
        self._fit()

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        words = re.findall(r"[a-z0-9_]+", text.lower())
        bigrams = [f"{words[i]}_{words[i + 1]}" for i in range(len(words) - 1)]
        return words + bigrams

    def _vectorize(self, tokens: List[str]) -> Dict[str, float]:
        counts = Counter(tokens)
        total = max(len(tokens), 1)
        vec: Dict[str, float] = {}
        for tok, cnt in counts.items():
            if tok in self.idf:
                vec[tok] = (cnt / total) * self.idf[tok]
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm > 0.0:
            for tok in vec:
                vec[tok] /= norm
        return vec

    def _fit(self) -> None:
        n_docs = len(self.docs)
        df: Counter[str] = Counter()
        for tokens, _ in self.docs:
            for tok in set(tokens):
                df[tok] += 1
        self.idf = {
            tok: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
            for tok, freq in df.items()
        }
        self.doc_vectors = [
            (self._vectorize(tokens), label) for tokens, label in self.docs
        ]

    @staticmethod
    def _cosine(v1: Dict[str, float], v2: Dict[str, float]) -> float:
        if len(v1) > len(v2):
            v1, v2 = v2, v1
        return sum(val * v2[tok] for tok, val in v1.items() if tok in v2)

    def predict_proba(self, text: str) -> Dict[str, float]:
        q_vec = self._vectorize(self._tokenize(text))
        best_per_intent: Dict[str, float] = {label: 0.0 for label in INTENT_LABELS}
        for d_vec, label in self.doc_vectors:
            sim = self._cosine(q_vec, d_vec)
            if sim > best_per_intent[label]:
                best_per_intent[label] = sim

        max_score = max(best_per_intent.values())
        if max_score == 0.0:
            uniform = 1.0 / len(INTENT_LABELS)
            return {label: uniform for label in INTENT_LABELS}

        exps = {
            label: math.exp((score - max_score) / self.temperature)
            for label, score in best_per_intent.items()
        }
        total_exp = sum(exps.values())
        return {label: val / total_exp for label, val in exps.items()}


# The earlier similarity classifier is kept above as an evaluation baseline.
_CLASSIFIER = None


def _classifier():
    """Load the trained model on first use, so training can run without one."""
    global _CLASSIFIER
    if _CLASSIFIER is None:
        _CLASSIFIER = IntentModel.load()
    return _CLASSIFIER


# Common words used to tell the supported languages apart.
_MS_WORDS = set(
    "nak bas pukul boleh bolehkah macam kat tak ialah kereta pejabat bilik percuma pelajar yuran beg kad "
    "jadual bila esok mahu awak tandas kedai berhampiran dapatkan sila petang tempah telefon nombor cuti "
    "pelawat bangunan tingkat pelekat kemudahan ahad isnin jumaat lapar sedap tugasan rosak kerosakan "
    "bagaimanakah manakah manakan mendapatkan bayaran duit kesihatan ujian subjek laluan "
    "kursus bergraduat pengajian pensyarah penyelia dekan peperiksaan kehadiran acara "
    "kena tiada gila sangat sahaja kau korang penat geram letih pinjam sial siot bodoh babi celaka "
    "tunjuk kaunseling aduan kecemasan bayarkan tempahkan hantar emel lawak".split()
)
_ID_WORDS = set(
    "mau gimana dimana bisa bisakah mahasiswa kantor gedung gratis mobil kapan besok kamar uang apakah jadwal "
    "dosen nggak enak warung stiker libur pengunjung lantai jumat senin rute situs nomor kuliah "
    "sore biaya kesehatan fakultas teknik resmi menemukan rusak kerjakan kirim konseling "
    "tersedia sebelah bagian menghubungkan menghubungi kantin mulai stadion "
    "musala gerbang siang sandi nilai tampilkan aturan keluhan mengurus "
    "sks magang jurusan skripsi ipk pembimbing krs "
    "banget capek anjir anjay bangsat goblok "
    "membawa saja beli camilan teman bandara".split()
)
_MS_ID_WORDS = set(
    "syarat cara akan datang untuk "
    "di ke dari mana pergi saya ada dan atau yang untuk berapa makan makanan buka tutup siapa apa hilang "
    "perpustakaan dekat tolong bagaimana cara hari dengan pada lokasi waktu malam pagi buku parkir letak "
    "terletak letaknya masjid klinik sarapan murah perlu naik jam minggu anda ini itu tempat jalan kaki "
    "sakit perut demam lapar tekanan rasa sedih lupa curi tidak sudah belum macam aku "
    "terdekat paling dompet daftar tugas kopi harga ganti kelas pintu masuk setelah sebelum".split()
)
_EN_WORDS = set(
    "where how what when which who why from to walk food open hours is are am the can could do does did my me "
    "for near any show a an of in at on there please get find need want i you it this that much many have "
    "has with and or take tell give not close closes meal meals be will should would".split()
)


def _detect_language_fallback(text: str) -> Tuple[str, bool]:
    """Heuristic detector for en, ms, zh, id. Returns (detected_language, uncertain)."""
    cleaned = text.strip()
    if not cleaned:
        return "unknown", True

    if re.search(r"[\u4e00-\u9fff]", cleaned):
        return "zh", False

    tokens = set(re.findall(r"[a-zA-Z]+", cleaned.lower()))
    ms_hits, id_hits, shared_hits, en_hits = (
        len(tokens & words) for words in (_MS_WORDS, _ID_WORDS, _MS_ID_WORDS, _EN_WORDS)
    )
    local_hits = ms_hits + id_hits + shared_hits
    # "bus" and "jam berapa" are the Indonesian forms of "bas" and "pukul berapa".
    if local_hits and not ms_hits and ("bus" in tokens or {"jam", "berapa"} <= tokens):
        id_hits += 1
    # Shared words alone do not separate the two; Malay is the campus default.
    local_language = "id" if id_hits > ms_hits else "ms"
    if local_hits and en_hits:
        # Mixed input: follow the language that supplies more of the words.
        return ("en" if en_hits > local_hits else local_language), True
    if local_hits:
        return local_language, False
    if en_hits:
        return "en", False
    return "unknown", True


def _normalise(text: str) -> str:
    """Lowercases, cleans punctuation, and preserves canonical PLACE_* and BUS_* IDs."""
    norm = re.sub(r"[?!.,;:()\"'？。！，]+", " ", text.strip().lower())
    norm = re.sub(r"\s+", " ", norm).strip()

    for alias in sorted(FIXTURE_BUS_ALIASES, key=len, reverse=True):
        bus_id = FIXTURE_BUS_ALIASES[alias]
        norm = re.sub(rf"\b{re.escape(alias)}\b", f" {bus_id} ", norm)

    for alias in sorted(FIXTURE_PLACE_ALIASES, key=len, reverse=True):
        place_id = FIXTURE_PLACE_ALIASES[alias]
        if re.search(r"[\u4e00-\u9fff]", alias):
            norm = norm.replace(alias, f" {place_id} ")
        else:
            norm = re.sub(rf"(?<![a-zA-Z0-9_]){re.escape(alias)}(?![a-zA-Z0-9_])", f" {place_id} ", norm)
    canonical_ids = set(FIXTURE_PLACE_ALIASES.values()) | set(FIXTURE_BUS_ALIASES.values())
    norm = re.sub(
        r"\b(?:place|demo|bus)_[a-z0-9_]+\b",
        lambda match: match[0].upper() if match[0].upper() in canonical_ids else match[0],
        norm,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", norm).strip()


def _fallback_bridge_to_english(normalised_text: str, source_lang: str) -> str:
    """Maps common Malay/Indonesian/Mandarin phrases to English while keeping IDs intact."""
    if source_lang == "en":
        return normalised_text

    bridged = normalised_text
    for src, tgt in sorted(FALLBACK_PHRASE_BRIDGE.items(), key=lambda kv: len(kv[0]), reverse=True):
        phrase = re.escape(src)
        if src.isascii():
            phrase = rf"(?<![A-Za-z0-9_]){phrase}(?![A-Za-z0-9_])"
        bridged = re.sub(phrase, f" {tgt} ", bridged)

    return re.sub(r"\s+", " ", bridged).strip()


_PLACE_ID = r"\b(?:PLACE|DEMO)_[A-Z0-9_]+\b"
_PICKUP = r"(?:takes?|gets?|ferr(?:y|ies)) me out of|picks? me up (?:at|from)"
_DROPOFF = r"drops? me (?:off )?at|lets? me off (?:at|near|beside|outside)"
_ORIGIN = re.compile(
    rf"(?:\b(?:from|di|starting at|board at|get on at|i am at|i m at|(?:my )?starting point is|{_PICKUP})\b|在)"
    rf"\s+(?:either\s+)?(?:the\s+)?({_PLACE_ID})"
    rf"|({_PLACE_ID})\s+is\s+(?:my|the)\s+starting point\b"
)
_DESTINATION = re.compile(
    rf"(?:\b(?:to|go|reach|pergi|(?:my )?destination is|{_DROPOFF})\b|去)"
    rf"\s+(?:either\s+)?(?:the\s+)?({_PLACE_ID})"
    rf"|({_PLACE_ID})\s+is\s+(?:my|the)\s+destination\b"
)
_BETWEEN = re.compile(rf"\bbetween (?:the )?({_PLACE_ID}) and (?:the )?({_PLACE_ID})")
_VAGUE = re.compile(
    r"(?:\s|\b(?:hi|hello|hey|help|me|please|pls|i|need|can|you|tolong|bantu|saya|hai|halo)\b|你好|您好|帮帮我|请|救命)+"
)
_DIRECTION = re.compile(rf"\b(?:go|walk|get to|directions?|pergi|{_PICKUP}|{_DROPOFF})\b|去")
_SOURCE_MARKER = re.compile(r"\bfrom\b")
_ALTERNATIVE = re.compile(r"\s*(?:\b(?:or|atau)\b|或者|或)")
_WAYPOINT = re.compile(r"\b(?:via|with a stop at)\b")
_SCHEDULE_QUESTION = re.compile(
    r"^(?:what time|when)\b.+\b(?:shuttle|bus(?:_[a-z0-9]+)?)\b"
    r".+\b(?:leave|depart|arrive|start)\w*\b", re.IGNORECASE
)
_FOOD_CUE = re.compile(
    r"\b(?:food|makanan?|eat|caf[eé]s?|cafeterias?|meals?|restaurants?|"
    r"lunch(?:es)?|dinner|breakfast|halal|vegetarian|vegan)\b"
)
_FOOD_SERVICE_DETAIL = re.compile(r"\b(?:opening|hours?|closes?|what time|when)\b")
_FOOD_TRANSACTION = re.compile(r"\b(?:order|buy|pay for)\s+(?:me|for me)\b")
_PARKING = re.compile(r"\b(?:parking|parkir|tempat letak kereta)\b")
_PARKING_CHARGE = re.compile(
    r"\b(?:fees?|charges?|costs?|price|pay|free|how much|bayaran|berapa|biaya|tarif)\b"
)
_MEAL_PRICE = re.compile(r"\b(?:price|cost|how much|cheap|affordable|murah|harga)\b")
_FOOD_AT_KNOWN_PLACE = re.compile(
    rf"\b(?:at|near|around|in|di|dekat)\s+(?:the\s+)?{_PLACE_ID}"
)
_PLACE_LIST = re.compile(
    rf"({_PLACE_ID})\s+(?:and|or|dan|atau)\s+(?:the\s+)?({_PLACE_ID})"
)
_FOOD_LOCATION_LIST = re.compile(
    r"\b(?:at|near|around|in|di)\s+(?P<first>[\w ]+?)\s+(?:and|or|dan|atau)\s+"
    r"(?!(?:am|are|can|could|do|does|how|is|what|where|which|will|would)\b)"
    r"(?:the\s+)?(?P<second>\w+)"
)


def _food_comparison(text: str) -> Tuple[bool, bool]:
    """Return whether the question compares places and whether a place is unresolved."""
    if not _FOOD_CUE.search(text) or _FOOD_SERVICE_DETAIL.search(text):
        return False, False
    locations = _FOOD_LOCATION_LIST.search(text)
    if locations:
        first_ids = re.findall(_PLACE_ID, locations["first"])
        second = locations["second"]
        if not first_ids or not re.fullmatch(_PLACE_ID, second):
            return True, True
        return first_ids[-1] != second, False
    places = _PLACE_LIST.search(text)
    return bool(places and places[1] != places[2]), False


def _endpoint_candidates(pattern: re.Pattern, text: str) -> Tuple[set[str], bool]:
    candidates = set()
    has_alternative = False
    for match in pattern.finditer(text):
        candidates.add(match[1] or match[2])
        has_alternative |= bool(_ALTERNATIVE.match(text, match.end()))
    return candidates, has_alternative


def _extract_entities(
    raw_lower: str, normalised: str, internal_en: str, intent: str
) -> Tuple[Optional[str], Optional[str], Optional[str], bool, bool]:
    ids = list(dict.fromkeys(re.findall(_PLACE_ID, normalised)))
    raw_tokens = set(re.findall(r"[a-z0-9_]+", raw_lower))
    ambiguous = (not ids and bool(raw_tokens & FIXTURE_AMBIGUOUS_WORDS)) or (
        "PLACE_N28" in ids and bool(re.search(r"\bn28\b", raw_lower))
    )

    origins, alternative_origin = _endpoint_candidates(_ORIGIN, internal_en)
    destinations, alternative_destination = _endpoint_candidates(_DESTINATION, internal_en)
    shorthand = re.match(rf"^({_PLACE_ID})\s+to\b", internal_en)
    if shorthand and destinations and not origins and not _SOURCE_MARKER.search(internal_en):
        origins.add(shorthand[1])
    explicit_route = bool(
        (destinations and (origins or _SOURCE_MARKER.search(internal_en)))
        or ((origins or destinations) and _DIRECTION.search(internal_en))
    )
    if not explicit_route and intent != "route":
        return None, None, ids[0] if len(ids) == 1 else None, ambiguous, False

    # N28 and N28A share a bus stop, so a journey does not need that question.
    ambiguous = ambiguous and not ids
    origin_id = next(iter(origins)) if len(origins) == 1 and not alternative_origin else None
    destination_id = (
        next(iter(destinations)) if len(destinations) == 1 and not alternative_destination else None
    )
    # Preserve the other endpoint when a role is ambiguous. Unassigned extra
    # places otherwise need clarification because they could be waypoints.
    if _WAYPOINT.search(internal_en) or (
        len(ids) > 2 and set(ids) - origins - destinations
        and not (alternative_origin or alternative_destination)
    ):
        return None, None, None, True, explicit_route
    if origin_id and origin_id == destination_id:
        ambiguous = True

    return origin_id, destination_id, None, ambiguous, explicit_route


def understand(text: str, language: str = "auto") -> Dict[str, Any]:
    """Shared Group 6 understanding contract."""
    detected_lang, detect_uncertain = _detect_language_fallback(text)

    source_lang = detected_lang if detected_lang in SUPPORTED_LANGUAGES else "en"
    reply_lang = source_lang if not language or language == "auto" else (
        language if language in SUPPORTED_LANGUAGES else "en"
    )

    normalised = _normalise(text)
    # Mixed input keeps its phrase bridge even when most words are English.
    bridge_lang = "ms" if source_lang == "en" and detect_uncertain else source_lang
    internal_en = _fallback_bridge_to_english(normalised, bridge_lang)
    internal_en = _BETWEEN.sub(r"from \1 to \2", internal_en)

    probs = _classifier().predict_proba(normalised)
    ranked = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)
    intent, confidence = ranked[0][0], float(ranked[0][1])
    second_conf = float(ranked[1][1]) if len(ranked) > 1 else 0.0
    if _SCHEDULE_QUESTION.search(internal_en):
        intent = "faq"
        place_ids = set(re.findall(_PLACE_ID, normalised))
        origin_id, destination_id, place_id, ambiguous_entity, explicit_route = (
            None, None, next(iter(place_ids)) if len(place_ids) == 1 else None, False, False
        )
    else:
        origin_id, destination_id, place_id, ambiguous_entity, explicit_route = _extract_entities(
            text.strip().lower(), normalised, internal_en, intent
        )

    if explicit_route and intent != "unsupported":
        intent = "route"

    clear_food_request = False
    food_transaction = bool(_FOOD_CUE.search(internal_en) and _FOOD_TRANSACTION.search(internal_en))
    if food_transaction and not explicit_route:
        intent = "unsupported"
    if not explicit_route and not food_transaction and (
        intent != "unsupported" or _MEAL_PRICE.search(internal_en)
    ):
        compares_food_locations, unresolved_location = _food_comparison(internal_en)
        place_ids = set(re.findall(_PLACE_ID, normalised))
        single_food_location = bool(
            len(place_ids) == 1
            and _FOOD_AT_KNOWN_PLACE.search(internal_en)
            and _FOOD_CUE.search(internal_en)
            and not _FOOD_SERVICE_DETAIL.search(internal_en)
        )
        if single_food_location or (compares_food_locations and intent != "unsupported"):
            intent = "food"
            origin_id = destination_id = None
            place_id = next(iter(place_ids)) if len(place_ids) == 1 else None
            ambiguous_entity |= unresolved_location
            clear_food_request = not ambiguous_entity

    parking_faq = bool(
        not explicit_route and _PARKING.search(internal_en) and _PARKING_CHARGE.search(internal_en)
        and not re.search(r"\b(?:pay (?:my|for me)|book|reserve)\b", internal_en)
    )
    if parking_faq:
        intent = "faq"
        origin_id = destination_id = None

    # A greeting or bare plea names no topic, so ask rather than refuse.
    vague = bool(_VAGUE.fullmatch(normalised))
    if vague:
        intent = "faq"

    # The classifier score measures the label prediction, not the certainty
    # of independently identified endpoints.
    low_confidence = confidence < CONFIDENCE_THRESHOLD or confidence - second_conf < AMBIGUITY_MARGIN
    clarification_needed = bool(
        intent != "unsupported" and not clear_food_request and not parking_faq
        and (
            (low_confidence and not (explicit_route and origin_id and destination_id))
            or ambiguous_entity
            or vague
            or (intent == "route" and not (origin_id and destination_id))
            or (detect_uncertain and not (origin_id or destination_id or place_id))
        )
    )

    return {
        "normalised_text": normalised,
        "detected_language": detected_lang,
        "reply_language": reply_lang,
        "intent": intent,
        "confidence": round(confidence, 4),
        "origin_id": origin_id,
        "destination_id": destination_id,
        "place_id": place_id,
        "clarification_needed": clarification_needed,
    }
