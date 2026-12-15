"""Runs the worker's own story check (ryagram/worker/schema.py validate_story, and validate_params for the contact sheet job the page sends) on every
story the new builder can send, as written by tools/builder-flow-stories.mjs (Ryan 12-14: ENGINE's worker story fix 64498080).

    py -I -B tools/check-builder-stories.py --engine <Ryagram tree with ryagram/worker/schema.py> <stories.jsonl>

The worker's dataset allow-list and its per-dataset views are its CONFIG, not code, and are not read here: the allow-list is taken as the datasets the
stories name (each story must name only its own dataset), and no views list is applied. Exit 0 when every story passes; 1 with each refusal printed.
"""
import argparse
import json
import sys
from collections import Counter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("stories")
    a = ap.parse_args()
    sys.path.insert(0, a.engine)
    from ryagram.worker import schema as ws  # noqa: E402  the worker's own module
    rows = [json.loads(line) for line in open(a.stories, encoding="utf-8") if line.strip()]
    allowed = {r["ds"] for r in rows}
    bad, seen = [], Counter()
    for r in rows:
        ch = r["choice"]
        clip = next(c for c in r["story"]["sequence"]["clips"] if c.get("kind") == "render")
        seen[(clip["view"], tuple(sorted((clip.get("settings") or {}).keys())))] += 1
        if clip["dataset"] != r["ds"]:
            bad.append((r["ds"], ch, [f"render clip names {clip['dataset']}"]))
            continue
        try:
            ws.validate_story(json.dumps(r["story"]), datasets=allowed)
        except ws.Rejected as exc:
            bad.append((r["ds"], ch, list(getattr(exc, "errors", [str(exc)]))))
    try:
        ws.validate_params("contact_sheet", {})
        params_ok = True
    except ws.Rejected as exc:
        params_ok = False
        bad.append(("(job)", {"job": "contact_sheet"}, list(getattr(exc, "errors", [str(exc)]))))
    print(json.dumps({"stories": len(rows), "datasets": len(allowed), "refused": len(bad), "contact_sheet_params_ok": params_ok,
                      "shapes": {f"{v} {'+'.join(k) or '-'}": n for (v, k), n in sorted(seen.items())}}, indent=1))
    for ds, ch, errs in bad[:40]:
        print("REFUSED", ds, json.dumps(ch), " | ".join(errs)[:300])
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
