"""Usage: python -m scripts.feeds.sync [news|deadlines|all] [--data-dir PATH]."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from . import deadlines, news


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", choices=("all", "news", "deadlines"), default="all", nargs="?")
    parser.add_argument("--data-dir", type=Path,
                        default=os.getenv("FEEDS_DATA_DIR") or os.getenv("RESEARCH_HUB_DATA_DIR") or Path(__file__).resolve().parents[2] / "data")
    args = parser.parse_args()
    jobs = {"news": news.synchronize, "deadlines": deadlines.synchronize}
    if args.feed != "all":
        jobs = {args.feed: jobs[args.feed]}
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = {name: pool.submit(run, args.data_dir) for name, run in jobs.items()}
        states = {}
        for name, future in futures.items():
            result = future.result()
            if name == "news":
                states.update({s["name"]: s["status"] for s in result["sources"]})
            else:
                states[name] = result["status"]
    print(json.dumps(states, ensure_ascii=False))
    return int(any(status != "ok" for status in states.values()))


if __name__ == "__main__":
    raise SystemExit(main())
