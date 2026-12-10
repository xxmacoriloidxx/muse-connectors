#!/usr/bin/env python3
"""decide3: run one decisions request on three models and report agreement.

Usage: decide3.py <request_json_file> <slug>

The request JSON uses the OpenRouter form: {"state": "...", "questions": {...}}.
Gemini Decision 1 receives the same content with "input" instead of "state".

Models:
  - Gemini Decision 1            (via custom.gemini gemini.py decide)
  - Perplexity Decider V1.3      (OpenRouter /api/alpha/decisions)
  - Perplexity Decider Flash V1.3 (OpenRouter /api/alpha/decisions)

Output: a per-question agreement table on stdout, plus a full record file
(requests and responses for all three models) written to
~/workspace/goals/ai-3/files/decisions-calls/<date>_<slug>.md
so the external-call recording rule is satisfied by the script itself.
Agreement for noul questions: all three on the same side of 0.5.
Agreement for choice questions: all three pick the same top option.
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HOME = Path.home()
GEMINI = HOME / "workspace/custom-connectors/custom.gemini/bin/gemini.py"
OR_DECISIONS = HOME / "workspace/custom-connectors/custom.openrouter/bin/openrouter_decisions.py"
RECORD_DIR = HOME / "workspace/goals/ai-3/files/decisions-calls"

OR_MODELS = [
    ("Decider V1.3", "perplexity/pplx-decider-v1.3:free"),
    ("Decider Flash", "perplexity/pplx-decider-flash-v1.3:free"),
]


def run_gemini(req: dict) -> dict:
    gem_req = {"input": req["state"], "questions": req["questions"]}
    p = subprocess.run(
        [sys.executable, str(GEMINI), "decide"],
        input=json.dumps(gem_req, ensure_ascii=False),
        capture_output=True, text=True, timeout=300,
    )
    if p.returncode != 0:
        return {"error": (p.stderr or p.stdout)[-500:]}
    return json.loads(p.stdout)


def run_openrouter(model_id: str, req_path: str) -> dict:
    p = subprocess.run(
        [sys.executable, str(OR_DECISIONS), model_id, req_path],
        capture_output=True, text=True, timeout=300,
    )
    if p.returncode != 0:
        return {"error": (p.stderr or p.stdout)[-500:]}
    return json.loads(p.stdout)


def summarize(name: str, answers: dict, questions: dict) -> dict:
    """Return {question: ('noul', p_true) or ('choice', top_option, conf) or ('score', value)}"""
    out = {}
    for qname, q in questions.items():
        a = (answers or {}).get(qname)
        if not a:
            out[qname] = None
            continue
        qtype = q.get("type")
        if qtype == "noul" and "noul" in a:
            out[qname] = ("noul", float(a["noul"]))
        elif qtype == "choice":
            probs = a.get("probabilities") or {}
            if probs:
                top = max(probs, key=probs.get)
                out[qname] = ("choice", top, float(probs[top]))
            else:
                out[qname] = None
        elif qtype == "score":
            val = a.get("score", a.get("value"))
            out[qname] = ("score", float(val)) if val is not None else None
        else:
            out[qname] = None
    return out


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    req_path, slug = sys.argv[1], sys.argv[2]
    req = json.loads(Path(req_path).read_text(encoding="utf-8"))
    questions = req["questions"]

    results = {}   # display name -> raw response
    results["Decision 1"] = run_gemini(req)
    for disp, mid in OR_MODELS:
        results[disp] = run_openrouter(mid, req_path)

    summaries = {}
    for disp, resp in results.items():
        summaries[disp] = summarize(disp, resp.get("answers") or {}, questions)

    names = list(results.keys())
    lines = []
    lines.append(f"decide3 results: {slug}")
    lines.append("question | " + " | ".join(names) + " | verdict")
    split = []
    for qname in questions:
        cells = []
        vals = []
        for n in names:
            s = summaries[n].get(qname)
            if s is None:
                cells.append("ERR")
            elif s[0] == "noul":
                cells.append(f"{s[1]:.3f}")
                vals.append(s[1])
            elif s[0] == "choice":
                cells.append(f"{s[1]} ({s[2]:.2f})")
                vals.append(s[1])
            else:
                cells.append(f"{s[1]:.1f}")
                vals.append(s[1])
        if len(vals) == 3 and all(v is not None for v in vals):
            if isinstance(vals[0], float) and questions[qname].get("type") == "noul":
                agree = all(v >= 0.5 for v in vals) or all(v < 0.5 for v in vals)
                verdict = "AGREE" if agree else "SPLIT"
            elif isinstance(vals[0], str):
                verdict = "AGREE" if len(set(vals)) == 1 else "SPLIT"
            else:
                verdict = f"spread {max(vals) - min(vals):.1f}"
        else:
            verdict = "INCOMPLETE"
        if verdict == "SPLIT":
            split.append(qname)
        lines.append(f"{qname} | " + " | ".join(cells) + f" | {verdict}")
    if split:
        lines.append("SPLIT questions (escalate): " + ", ".join(split))
    else:
        lines.append("No splits: all questions agreed across the three models.")

    RECORD_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    rec = RECORD_DIR / f"{stamp}_{slug}.md"
    body = [f"# decide3 run: {slug}", "", f"- Date: {datetime.now().isoformat(timespec='seconds')}",
            "- Models: Gemini Decision 1 / Perplexity Decider V1.3 / Perplexity Decider Flash V1.3",
            "", "## Summary", "", "```", *lines, "```", "", "## Request (full, OpenRouter form)", "",
            "```json", json.dumps(req, ensure_ascii=False, indent=1), "```", ""]
    for disp, resp in results.items():
        body += [f"## Response (full): {disp}", "", "```json",
                 json.dumps(resp, ensure_ascii=False, indent=1), "```", ""]
    rec.write_text("\n".join(body), encoding="utf-8")

    print("\n".join(lines))
    print(f"record: {rec}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
