"""Record the answers of a running stack so the demo can be served as plain static files.

The demo is read only, so everything a visitor can ask for is known in advance: the graph at every slider
position, every student's paper, and the explanation of every linked pair. This script asks the real API
(backend, database and model) for all of it and writes JSON files. The website then replays them in the
browser, with no server behind it. Nothing is invented: every number comes from the real engine.

Usage, with the seeded stack running (``docker compose up -d`` and ``seed_demo.py``)::

    python scripts/demo_data/export_static_demo.py            # writes demo/static-data
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

REPO = Path(__file__).resolve().parents[2]
THRESHOLDS = [round(0.2 + 0.05 * i, 2) for i in range(16)]  # the slider: 20% ... 95%


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--out", default=str(REPO / "demo" / "static-data"))
    parser.add_argument("--username", default="prof_meera")
    parser.add_argument("--password", default="demo-pass-123")
    args = parser.parse_args()

    out = Path(args.out)
    (out / "submissions").mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("*.json")) + list((out / "submissions").glob("*.json")):
        old.unlink()

    client = httpx.Client(base_url=args.api + "/api", timeout=120)
    login = client.post("/login", json={"username": args.username, "password": args.password})
    login.raise_for_status()
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}

    def get(path: str, **params) -> dict:
        res = client.get(path, headers=headers, params=params)
        res.raise_for_status()
        return res.json()

    def write(name: str, data: object) -> None:
        (out / name).write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    courses = get("/instructor/courses")
    course_id = courses["courses"][0]["id"]
    assignments = get(f"/instructor/assignments/{course_id}")
    assignment_id = assignments["assignments"][0]["id"]
    submissions = get(f"/instructor/submissions/{assignment_id}")
    reports = get(f"/instructor/similarity-reports/{assignment_id}")
    write(
        "meta.json",
        {
            "login": {"username": args.username, "password": args.password, "user_id": login.json()["user_id"]},
            "course_id": course_id,
            "assignment_id": assignment_id,
            "courses": courses,
            "assignments": assignments,
            "submissions": submissions,
            "reports": reports,
        },
    )
    print(f"course {course_id}, assignment {assignment_id}")

    for t in THRESHOLDS:
        graph = get(f"/graph/assignment/{assignment_id}/collusion", threshold=t)
        write(f"graph-{t:.2f}.json", graph)
        print(f"  graph {int(t * 100):2d}%: {len(graph['graph']['edges']):4d} links, {len(graph['communities'])} groups")

    lowest = get(f"/graph/assignment/{assignment_id}/collusion", threshold=THRESHOLDS[0])
    ids = [n["id"] for n in lowest["graph"]["nodes"]]

    def paper(sid: int) -> None:
        write(f"submissions/{sid}.json", get(f"/graph/submission/{sid}"))

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(paper, ids))
    print(f"  {len(ids)} papers")

    pairs = [(min(e["source"], e["target"]), max(e["source"], e["target"])) for e in lowest["graph"]["edges"]]

    def explain(pair: tuple[int, int]) -> tuple[str, dict]:
        res = client.post("/explain/compare", headers=headers, json={"submission_id_a": pair[0], "submission_id_b": pair[1]})
        res.raise_for_status()
        return f"{pair[0]}-{pair[1]}", res.json()

    explanations: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for done, (key, value) in enumerate(pool.map(explain, pairs), start=1):
            explanations[key] = value
            if done % 250 == 0 or done == len(pairs):
                print(f"  explanations {done}/{len(pairs)}")
    write("explain.json", explanations)

    size = sum(p.stat().st_size for p in out.rglob("*.json"))
    print(f"Wrote {sum(1 for _ in out.rglob('*.json'))} files, {size / 1024 / 1024:.1f} MB, to {out}")


if __name__ == "__main__":
    sys.exit(main())
