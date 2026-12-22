"""Run the local model against FAQ, fallback and route replies."""

import argparse
from dataclasses import asdict
import json
from time import perf_counter

from src.reply_translation import LocalReplyTranslator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_dir")
    model_dir = parser.parse_args().model_dir
    translator = LocalReplyTranslator(model_dir)
    cases = {
        "faq": ("UTM Fleet manages the campus shuttle buses.", ("UTM Fleet",)),
        "fallback": ("I do not have a verified answer for that question.", ()),
        "route_fixture": ("Take BUS-01 for 6 minutes. Change buses at stop C.", ("stop C",)),
    }
    for label, (reply, protected) in cases.items():
        for target in ("ms", "id", "zh"):
            started = perf_counter()
            result = translator.translate(reply, target, protected_terms=protected)
            print(json.dumps({
                "case": label, "requested": target, "seconds": round(perf_counter() - started, 3),
                **asdict(result),
            }, ensure_ascii=False))


if __name__ == "__main__":
    main()
