"""Parity check: 50 essays from test_predictions.csv vs live POST /score."""
from __future__ import annotations

import csv
import html
import json
import re
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PRED_CSV = Path(r"C:\Users\Home\Downloads\roberta_features_model\test_predictions.csv")
RAW_CSV = Path(r"C:\Users\Home\OneDrive\Desktop\cleaning\writing9_essays_4criteria.csv")
SCORE_URL = "http://localhost:8000/score"
N = 50
CRITERIA = [
    ("TA_pred", "taskResponse"),
    ("CC_pred", "coherenceCohesion"),
    ("LR_pred", "lexicalResource"),
    ("GR_pred", "grammaticalRangeAccuracy"),
]

_SPECIAL = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
}


def prepare_paragraphs(raw: str) -> list[str]:
    """Mirror of ielts_features.prepare_paragraphs (stdlib-only copy for host matching)."""
    t = html.unescape(str(raw))
    for old, new in _SPECIAL.items():
        t = t.replace(old, new)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if ord(ch) < 128 and (ch >= " " or ch in "\n\r\t"))
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    paras: list[str] = []
    for line in (re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n")):
        if not line:
            continue
        if paras and not re.search(r"[.!?:\"')]$", paras[-1]) and line[0].islower():
            paras[-1] += " " + line
        else:
            paras.append(line)
    return paras


def join_paras(essay: str) -> str:
    return " ".join(prepare_paragraphs(essay))


def score(question: str, essay: str) -> dict:
    body = json.dumps({"question": question, "essay": essay}).encode("utf-8")
    req = urllib.request.Request(
        SCORE_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    print("Building raw-essay index from", RAW_CSV.name, flush=True)
    index: dict[str, str] = {}
    with RAW_CSV.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            raw = row["essay"]
            key = join_paras(raw)
            if key and key not in index:
                index[key] = raw
    print(f"Indexed {len(index)} unique joined essays", flush=True)

    with PRED_CSV.open(encoding="utf-8", newline="") as f:
        preds = list(csv.DictReader(f))
    print(f"Loaded {len(preds)} prediction rows", flush=True)

    sample = preds[:N]
    identical = 0
    diffs = []
    big_bugs = []
    missing = 0
    latencies = []

    for i, row in enumerate(sample, 1):
        joined = row["essay_text"]
        question = row["essay_question"]
        raw = index.get(joined)
        if raw is None:
            # fallback: use joined text itself (no paragraph breaks)
            raw = joined
            missing += 1
            source = "joined_fallback"
        else:
            source = "raw"

        t0 = time.perf_counter()
        try:
            out = score(question, raw)
        except Exception as exc:  # noqa: BLE001
            print(f"[{i}/{N}] SCORE FAILED: {exc}", flush=True)
            diffs.append({"i": i, "error": str(exc)})
            continue
        ms = int((time.perf_counter() - t0) * 1000)
        latencies.append(out.get("latencyMs") or ms)

        expected = {api: float(row[pred]) for pred, api in CRITERIA}
        got = {k: float(out["criteriaScores"][k]) for _, k in CRITERIA}
        row_diffs = {}
        for k in expected:
            d = abs(got[k] - expected[k])
            if d > 1e-9:
                row_diffs[k] = {"expected": expected[k], "got": got[k], "delta": got[k] - expected[k]}
                if d > 0.5:
                    big_bugs.append({"i": i, "criterion": k, **row_diffs[k], "source": source})

        if not row_diffs:
            identical += 1
            print(f"[{i}/{N}] OK identical overall={out['overallBand']} latencyMs={latencies[-1]} ({source})", flush=True)
        else:
            diffs.append({"i": i, "diffs": row_diffs, "source": source, "overall": out["overallBand"]})
            print(f"[{i}/{N}] DIFF {row_diffs} ({source})", flush=True)

    print("\n=== PARITY SUMMARY ===", flush=True)
    print(f"tested={N} identical={identical} share={identical/N:.1%}", flush=True)
    print(f"any_diff={len(diffs)} big_bug_delta_gt_0.5={len(big_bugs)} raw_missing_used_fallback={missing}", flush=True)
    if latencies:
        print(
            f"latencyMs min={min(latencies)} median={sorted(latencies)[len(latencies)//2]} "
            f"max={max(latencies)} mean={sum(latencies)/len(latencies):.0f}",
            flush=True,
        )
    if diffs[:5]:
        print("examples of differences:", flush=True)
        for d in diffs[:5]:
            print(json.dumps(d, ensure_ascii=False), flush=True)
    if big_bugs:
        print("BUGS (>0.5 band):", flush=True)
        for b in big_bugs[:10]:
            print(json.dumps(b, ensure_ascii=False), flush=True)

    out_path = ROOT / "parity_results.json"
    out_path.write_text(
        json.dumps(
            {
                "identical": identical,
                "tested": N,
                "share": identical / N,
                "diffs": diffs,
                "big_bugs": big_bugs,
                "missing_raw": missing,
                "latencies": latencies,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("Wrote", out_path, flush=True)
    return 0 if not big_bugs else 2


if __name__ == "__main__":
    raise SystemExit(main())
