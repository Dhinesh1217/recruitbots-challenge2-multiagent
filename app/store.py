import json, os, threading

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_PATH = os.path.join(BASE, "data", "sources.json")
RUNS_PATH = os.path.join(BASE, "data", "runs.json")
_lock = threading.Lock()


def load_sources():
    with open(SOURCES_PATH, encoding="utf-8") as f:
        return json.load(f)


def add_source(doc):
    with _lock:
        sources = load_sources()
        doc = dict(doc)
        doc["id"] = f"user-{len(sources)+1}"
        sources.append(doc)
        with open(SOURCES_PATH, "w", encoding="utf-8") as f:
            json.dump(sources, f, indent=2)
        return doc


def load_runs():
    if not os.path.exists(RUNS_PATH):
        return {}
    with open(RUNS_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_run(run):
    with _lock:
        runs = load_runs()
        runs[run["run_id"]] = run
        with open(RUNS_PATH, "w", encoding="utf-8") as f:
            json.dump(runs, f, indent=2)
