#!/usr/bin/env python3
"""Report comparator-record coverage on changed Main sources at exact Git commits."""

import argparse
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER_DIR = "data/reference-audit"
DEPTH_SUFFIXES = ("", "/Simple", "/Technical")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def commit(root, revision):
    return git(root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()


def tree_paths(root, revision, directory):
    return set(git(root, "ls-tree", "-rz", "--name-only", revision, "--", directory).decode().split("\0")) - {""}


def main_source(path):
    return path.startswith("Main/") and path.endswith(".mediawiki")


def build_report(base, head, changed, main_paths, ledgers):
    associated = defaultdict(list)
    notices = []
    all_comparators = Counter()

    for ledger_path, ledger in sorted(ledgers.items()):
        facets = []
        # Preferred current shape: these are cluster-level observations. Never
        # upgrade them into a claim of a direct equivalent for each article.
        if ledger.get("article_paths"):
            facets.append(("recorded_cluster", ledger["article_paths"], ledger.get("comparators", [])))
        for group in ledger.get("comparative_audit", []):
            # Historical ledger uses a subject rather than exact article paths.
            candidates = [f"Main/{group['article']}{s}.mediawiki" for s in DEPTH_SUFFIXES]
            facets.append(("recorded_subject", [p for p in candidates if p in main_paths], group["surfaces"]))
        if not facets:
            notices.append({"ledger": ledger_path, "notice": "no mapped comparative scope"})

        for basis, paths, surfaces in facets:
            outcomes = Counter(item.get("outcome") or item.get("access") or "unreported" for item in surfaces)
            all_comparators.update(outcomes)
            for path in sorted(set(paths)):
                if path not in main_paths:
                    notices.append({"ledger": ledger_path, "path": path, "notice": "scope path absent at head"})
                elif surfaces:
                    associated[path].append({"ledger": ledger_path, "scope": basis, "reported_outcomes": dict(outcomes)})
                else:
                    notices.append({"ledger": ledger_path, "path": path, "notice": "no comparator outcomes"})

    files = [{"path": path, "change": changed[path],
              "comparative_audit": associated.get(path, []),
              "disposition": ("removed" if path not in main_paths else
                              "recorded" if associated.get(path) else "no_record_mapped")}
             for path in sorted(changed)]
    return {
        "base": base,
        "head": head,
        "counts": dict(Counter(row["disposition"] for row in files)),
        "ledger_count": len(ledgers),
        "ledger_outcomes": dict(all_comparators),
        "changed_main_sources": files,
        "scope_notices": notices,
        "limits": [
            "Coverage is a link to a ledger's declared scope, not a count of facts or claims verified.",
            "A cluster ledger may record only adjacent, unavailable, or unresolved comparators; preserve their outcomes verbatim.",
            "Outcomes count recorded comparison attempts per ledger, not unique sites and not one fresh lookup per article.",
            "No record mapped does not prove there was no research. Source-file coverage is not live or native MediaWiki verification."
        ],
    }


def read_report(root, base_ref, head_ref):
    base, head = commit(root, base_ref), commit(root, head_ref)
    old = {p for p in tree_paths(root, base, "Main") if main_source(p)}
    new = {p for p in tree_paths(root, head, "Main") if main_source(p)}
    changed_paths = git(root, "diff", "--no-renames", "--name-only", "-z", base, head, "--", "Main").decode().split("\0")
    changed = {p: "added" if p not in old else "removed" if p not in new else "changed"
               for p in changed_paths if main_source(p)}
    ledgers = {
        p: json.loads(git(root, "show", f"{head}:{p}"))
        for p in tree_paths(root, head, LEDGER_DIR) if p.endswith(".json")
    }
    return build_report(base, head, changed, new, ledgers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("head")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(read_report(args.root, args.base, args.head), ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
