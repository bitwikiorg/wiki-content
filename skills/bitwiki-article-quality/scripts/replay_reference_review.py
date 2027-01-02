#!/usr/bin/env python3
"""Replay the pinned BITwiki evidence workflow without making runtime claims."""

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = "data/reference-audit"
EXPORT = "scripts/export_reference_evidence.py"
QUERY = "scripts/check_reference_sparql.py"


def run(root, *args):
    return subprocess.run(
        [sys.executable, *map(str, args)], cwd=root, capture_output=True, check=False
    )


def metadata(result):
    return json.loads(result.stderr)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(root):
    ledgers = sorted((root / DATA).glob("*.json"))
    required = {"control-chart.json", "causality-learning.json", "process-capability-index.json"}
    if not required.issubset({p.name for p in ledgers}):
        raise ValueError("required Learning/Control chart/Process capability ledgers are unavailable")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    source_diff = subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", "Main", DATA, EXPORT, QUERY],
        cwd=root, check=False,
    )
    declared_access = Counter()
    for ledger in ledgers:
        for comparator in json.loads(ledger.read_bytes()).get("comparators", []):
            declared_access[comparator["outcome"]] += 1
    result = {
        "checkout": commit,
        "tracked_reference_inputs_match_head": source_diff.returncode == 0,
        "input_ledgers": {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in ledgers},
        "comparator_access": {
            "state": "recorded_not_rechecked",
            "reported_outcomes": dict(sorted(declared_access.items())),
        },
        "source": {"state": "not_run"},
        "render": {"state": "not_run", "reason": "No local MediaWiki article render invoked."},
        "query": {"state": "not_run"},
    }
    tsv = run(root, EXPORT, "--root", root, *ledgers)
    if tsv.returncode:
        result["source"] = {"state": "failed", "diagnostic": tsv.stderr.decode().strip()}
        return result, False
    rows = list(csv.DictReader(io.StringIO(tsv.stdout.decode()), delimiter="\t"))
    chart = [row for row in rows if row["article"] == "Control chart"]
    if {(r["presentation"], r["relation"]) for r in chart} != {
        ("Control chart/Simple", "cited_by"), ("Control chart", "supports_claim"),
        ("Control chart/Technical", "supports_claim"),
    } or len(chart) != 3:
        result["source"] = {"state": "failed", "diagnostic": "Unexpected Control chart selection"}
        return result, False
    with tempfile.TemporaryDirectory(prefix="bitwiki-evidence-") as tmp:
        scratch = Path(tmp)
        control = next(p for p in ledgers if p.name == "control-chart.json")
        stale = json.loads(control.read_bytes())
        link = next(row for row in stale["links"] if row["target_kind"] == "claim")
        link["target"] = link["target"].split("#", 1)[0] + "#Intentionally stale evaluation heading"
        bad = scratch / "stale-control-chart.json"
        bad.write_text(json.dumps(stale), encoding="utf-8")
        attempt = run(root, EXPORT, "--root", root, bad)
        diagnostics = metadata(attempt) if attempt.returncode in {0, 1} else {}
        stale_ok = (
            attempt.returncode == 1 and diagnostics.get("exported_rows") == 2
            and len(diagnostics.get("rejected", [])) == 1
            and diagnostics["rejected"][0]["reason"] == "expected one section for 'Intentionally stale evaluation heading'; found 0"
        )
        result["source"] = {
            "state": "passed" if stale_ok else "failed", "tsv_sha256": sha(tsv.stdout),
            "control_chart_associations": len(chart), **metadata(tsv),
            "stale_control_chart_rejected": stale_ok,
        }
        if not stale_ok:
            return result, False
        opts = (EXPORT, "--root", root, "--format", "nt")
        rdf = run(root, *opts, *ledgers)
        reverse = run(root, *opts, *reversed(ledgers))
        if rdf.returncode or reverse.returncode or not rdf.stdout or rdf.stdout != reverse.stdout:
            result["query"] = {"state": "failed", "diagnostic": "RDF export failed or is not order-invariant."}
            return result, False
        nt = scratch / "review.nt"
        nt.write_bytes(rdf.stdout)
        smk = run(root, QUERY, nt, "--ledger", root / DATA / "causality-learning.json")
        detail = (smk.stdout or smk.stderr).decode().strip()
        if smk.returncode == 2 and "RDFLib is required" in detail:
            result["query"] = {"state": "not_run", "reason": detail, "rdf_sha256": sha(rdf.stdout)}
            return result, False
        result["query"] = {
            "state": "passed" if smk.returncode == 0 else "failed",
            "runtime": "local RDFLib only; not a BITwiki, SMW, or Cargo query",
            "rdf_sha256": sha(rdf.stdout),
            "output": detail,
        }
        return result, smk.returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        report, ok = replay(args.root.resolve())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"replay unavailable: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
