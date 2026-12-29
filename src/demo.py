"""Show the current service and its NLP handoff; no route planner is simulated."""

import argparse
import json

from src.service import answer_question
from src.understanding import understand

SAMPLE_QUESTIONS = (
    "Nak pergi library from KDSE",
    "Nak pergi library from KDSE or KTDI",
    "Are halal and vegetarian meals available at Arked Cengal?",
    "Check my exam grades and CGPA",
    "Who manages the campus shuttle service?",
)


def demonstrate(question, language="auto"):
    """Inspect the deterministic parser and call the real shared app entry point."""
    fields = understand(question, language)
    response = answer_question(question, language)
    ready = bool(fields["intent"] == "route" and fields["origin_id"]
                 and fields["destination_id"] and not fields["clarification_needed"])
    return {
        "question": question,
        "nlp": fields,
        "planner_handoff": {
            "ready": ready,
            "available_endpoints": {
                "origin_id": fields["origin_id"],
                "destination_id": fields["destination_id"],
            } if fields["intent"] == "route" else None,
            "planner_connected": False,
            "planner_called": False,
            "received_by_planner": None,
            "execution_stops_at": "src.service._answer_question: route fallback"
            if ready else None,
        },
        "service_response": response,
        "student_sees": response["answer"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", help="Omit to run the five prepared demo inputs.")
    parser.add_argument("--language", choices=("auto", "en", "ms", "zh", "id"), default="auto")
    args = parser.parse_args()
    questions = (args.question,) if args.question else SAMPLE_QUESTIONS
    print(json.dumps([demonstrate(q, args.language) for q in questions], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
