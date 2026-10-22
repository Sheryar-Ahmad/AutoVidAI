"""Create a local demo or render a saved script from the command line."""

import argparse
from pathlib import Path
import queue
from .database import Database
from .pipeline import JobQueue
from .settings import Settings
from .script_generator import SAMPLE_SCRIPT, SAMPLE_TOPIC, SAMPLE_SOURCES
from .explainers import DRONE_SCRIPT,DRONE_TOPIC,DRONE_SOURCES


def main():
    parser = argparse.ArgumentParser(description="Render locally; no video is uploaded.")
    parser.add_argument("--demo", action="store_true", help="Render the original backup explainer")
    parser.add_argument("--drone-demo",action="store_true",help="Render an original animated drone explainer")
    parser.add_argument("--script", type=Path, help="Your reviewed narration text file")
    parser.add_argument("--topic", default="")
    parser.add_argument("--portrait", action="store_true")
    parser.add_argument("--media", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    if not (args.demo or args.drone_demo) and (not args.script or not args.topic):
        parser.error("Use --demo, or supply both --script and --topic")
    from .paths import initialize
    from main import lock_instance
    initialize()
    instance_lock = lock_instance()
    database = Database()
    jobs = JobQueue(database, Settings())
    try:
        video_id = jobs.submit({
            "topic": DRONE_TOPIC if args.drone_demo else SAMPLE_TOPIC if args.demo else args.topic,
            "script": DRONE_SCRIPT if args.drone_demo else SAMPLE_SCRIPT if args.demo else args.script.read_text(encoding="utf-8"),
            "sources": DRONE_SOURCES if args.drone_demo else SAMPLE_SOURCES if args.demo else "",
            "presentation":"Animated drone explainer" if args.drone_demo else "Footage & cards",
            "reviewed": True, "format": "Vertical 9:16" if args.portrait or args.drone_demo else "Landscape 16:9",
            "subtitles": True, "stock": False, "media": [str(p) for p in args.media],
        })
        while True:
            try:
                _, percent, message = jobs.events.get(timeout=1)
                print(f"{percent:3d}% {message}", flush=True)
            except queue.Empty:
                pass
            record = database.get(video_id)
            if record["status"] in {"created", "failed", "cancelled"}:
                if record["status"] != "created":
                    raise RuntimeError(record["message"])
                print("Saved: " + record["result"]["video"], flush=True)
                return
    finally:
        jobs.close()
        instance_lock.close()


if __name__ == "__main__":
    main()
