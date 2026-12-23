"""Compare a local Ollama route parser with the fixture-based UTM Buddy parser."""

import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.understanding import FIXTURE_PLACE_ALIASES, _normalise, understand


MODEL = "qwen2.5:1.5b"
PLACE_IDS = set(FIXTURE_PLACE_ALIASES.values())
INTENTS = ("route", "place", "unsupported")
FIELDS = ("intent", "origin_id", "destination_id")

# (question, expected intent, expected origin, expected destination)
CASES = (
    ("Nak pergi library from KDSE", "route", "PLACE_KDSE", "PLACE_PSZ"),
    ("Point me to KTDI starting at N28A", "route", "PLACE_N28A", "PLACE_KTDI"),
    ("I leave from PSZ and need to reach KDSE", "route", "PLACE_PSZ", "PLACE_KDSE"),
    ("Saya di N28A, nak ke Arked Meranti", "route", "PLACE_N28A", "PLACE_ARKED_MERANTI"),
    ("Ke PSZ dari Kolej Perdana naik apa?", "route", "PLACE_KP", "PLACE_PSZ"),
    ("我要去图书馆，我现在在计算机学院", "route", "PLACE_FC", "PLACE_PSZ"),
    ("Saya di library, mau ke Arked Cengal", "route", "PLACE_PSZ", "PLACE_ARKED_CENGAL"),
    ("How do I get to PSZ?", "route", None, "PLACE_PSZ"),
    ("How do I get from KDSE to the aquarium?", "route", "PLACE_KDSE", None),
    ("Where is Arked?", "place", None, None),
    ("Where can I buy coffee by the library?", "unsupported", None, None),
)

ROUTE_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"enum": INTENTS},
        "origin_id": {"enum": [None, *sorted(PLACE_IDS)]},
        "destination_id": {"enum": [None, *sorted(PLACE_IDS)]},
    },
    "required": FIELDS,
    "additionalProperties": False,
}


def model_parse(question, port):
    normalized_question = _normalise(question)
    mentions = sorted(PLACE_IDS.intersection(re.findall(r"\w+", normalized_question)))
    prompt = (
        "Extract route data from student questions in English, Malay, Indonesian, Mandarin "
        "or any mix of these. Intent 'route' asks how to get somewhere. Intent 'place' asks "
        "where a place is. All other intents are 'unsupported' for this task. "
        "Origin is where the student starts or is now, destination is where they want to go. "
        "Destination may appear first. The normalized question shows where each campus "
        "alias was replaced with an ID. Use only those IDs. Use null for missing, unknown, "
        "or ambiguous endpoints. Both endpoints must be null for a non-route intent. "
        "Return one JSON object with intent, origin_id and destination_id."
    )
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(
                {
                    "question": question,
                    "question_with_place_ids": normalized_question,
                    "mentioned_place_ids": mentions,
                },
                ensure_ascii=False,
            )},
        ],
        "format": ROUTE_SCHEMA,
        "stream": False,
        "options": {"temperature": 0, "seed": 42, "num_predict": 128},
    }
    request = Request(
        f"http://127.0.0.1:{port}/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with build_opener(ProxyHandler({})).open(request, timeout=60) as response:
        raw = json.load(response)
    result = json.loads(raw["message"]["content"])
    if not isinstance(result, dict) or set(result) != set(FIELDS):
        raise ValueError("Model output did not contain exactly the three expected fields")
    if result["intent"] not in INTENTS:
        raise ValueError("Model returned an invalid intent")
    endpoints = (result["origin_id"], result["destination_id"])
    for endpoint in endpoints:
        if endpoint is not None and endpoint not in mentions:
            raise ValueError("Model returned an endpoint that was not mentioned")
    if result["intent"] != "route" and endpoints != (None, None):
        raise ValueError("Non-route intent included route endpoints")
    return result


def evaluate(port):
    rows = []
    for question, *expected_values in CASES:
        expected = dict(zip(FIELDS, expected_values))
        current = understand(question)
        baseline = {field: current[field] for field in FIELDS}
        # This experiment groups FAQ and food under "unsupported" for route parsing.
        if baseline["intent"] not in INTENTS:
            baseline["intent"] = "unsupported"
        start = time.perf_counter()
        try:
            model = model_parse(question, port)
            error = None
        except (URLError, OSError, ValueError, TypeError, KeyError) as exc:
            model = None
            error = str(exc)
        rows.append({
            "question": question,
            "expected": expected,
            "baseline": baseline,
            "model": model,
            "model_error": error,
            "model_wall_seconds": round(time.perf_counter() - start, 3),
        })
    complete_routes = [
        row for row in rows
        if row["expected"]["origin_id"] and row["expected"]["destination_id"]
    ]
    return {
        "model": MODEL,
        "total": len(rows),
        "complete_routes": len(complete_routes),
        "all_cases_correct": {
            method: sum(row[method] == row["expected"] for row in rows)
            for method in ("baseline", "model")
        },
        "complete_routes_correct": {
            method: sum(row[method] == row["expected"] for row in complete_routes)
            for method in ("baseline", "model")
        },
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", help="Parse one question, or omit to run the smoke set.")
    parser.add_argument("--port", type=int, default=11434)
    args = parser.parse_args()
    if args.question:
        try:
            result = model_parse(args.question, args.port)
        except (URLError, OSError, ValueError, TypeError, KeyError) as exc:
            parser.exit(1, f"Local route parser failed: {exc}\n")
    else:
        result = evaluate(args.port)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(not args.question and any(row["model_error"] for row in result["cases"]))


if __name__ == "__main__":
    sys.exit(main())
