"""Chat with UTM Buddy in the terminal: python3 -B -m src.chat"""

import argparse

from src.service import answer_question


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--real-only", action="store_true", help="Turn off the labelled sample answers.")
    parser.add_argument("--language", choices=("auto", "en", "ms", "zh", "id"), default="auto")
    args = parser.parse_args()
    print("UTM Buddy. Type a question, or q to stop.")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question.casefold() in {"q", "quit", "exit"}:
            return
        if not question:
            continue
        reply = answer_question(question, args.language, demo_answers=not args.real_only)
        print("Buddy:", reply["answer"])
        for source in reply["sources"]:
            print(f"{source['title']}: {source['url']}")


if __name__ == "__main__":
    main()
