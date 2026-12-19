#!/usr/bin/env python3
"""Read exact Git trees to screen BITwiki subject families, without moving HEAD."""

import argparse
import importlib.util
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("scan_articles", Path(__file__).with_name("scan_articles.py"))
SCAN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCAN)
DEPTHS = {"Simple", "Technical", "Core"}
# Reviewed exceptions: navigation/Book Matter is not an extra encyclopedia subject.
ORIENTATION = {"Main Page"}
BOOK_MATTER = {
    "List of artificial intelligence algorithms",
    "Outline of artificial intelligence",
    "Outline of machine learning",
}
# The checkout documents this slash-title exception in Main/AdS/README.md.
SLASH_SUBJECTS = {"AdS/CFT correspondence"}
REDIRECT = re.compile(r"^\s*#redirect\s*(?:\[\[|$)", re.I)
MERMAID = re.compile(r"{{\s*#(?:tag\s*:\s*)?mermaid\b|<mermaid\b", re.I)


def git(root, *args, data=None):
    return subprocess.check_output(["git", "-C", str(root), *args], input=data)


def snapshot(root, ref):
    sha = git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    entries = []
    for record in git(root, "ls-tree", "-r", "-z", sha, "--", "Main").split(b"\0"):
        if record:
            metadata, path = record.split(b"\t", 1)
            mode, kind, oid = metadata.split()
            if kind == b"blob" and mode in {b"100644", b"100755"} and path.endswith(b".mediawiki"):
                entries.append((path.decode(), oid))
    if not entries:
        return sha, {}
    raw = git(root, "cat-file", "--batch", data=b"\n".join(oid for _, oid in entries) + b"\n")
    sources = {}
    offset = 0
    for path, oid in entries:
        stop = raw.index(b"\n", offset)
        object_id, kind, size = raw[offset:stop].split()
        assert object_id == oid and kind == b"blob", path
        start, end = stop + 1, stop + 1 + int(size)
        assert raw[end:end + 1] == b"\n", path
        sources[path] = raw[start:end].decode("utf-8")
        offset = end + 1
    assert offset == len(raw)
    return sha, sources


def summarize(sources):
    roles = Counter()
    canon = {}
    depths = defaultdict(dict)
    excluded = {}
    for path, raw in sorted(sources.items()):
        parts = PurePosixPath(path).parts
        if len(parts) < 2 or parts[0] != "Main" or not path.endswith(".mediawiki"):
            continue
        title = path[5:-10]
        depth = parts[-1][:-10]
        parent = title.rsplit("/", 1)[0]
        source = SCAN.NO_PARSE.sub("", raw)
        if REDIRECT.match(source):
            role = "redirect"
        elif title in ORIENTATION:
            role = "orientation"
        elif title in BOOK_MATTER or parent in BOOK_MATTER and depth in DEPTHS:
            role = "reviewed_book_matter"
        elif len(parts) > 2 and depth in DEPTHS:
            role = "reading_source"
            depths[parent][depth] = source
        elif len(parts) > 2 and title not in SLASH_SUBJECTS:
            role = "other_nested_source"
        else:
            role = "canonical_subject"
            canon[title] = source
        roles[role] += 1
        if role not in {"canonical_subject", "reading_source"}:
            excluded[path] = role
    signals = {}
    for title, source in canon.items():
        available = depths.get(title, {})
        presentations = {"canonical": source, **{key: available[key] for key in ("Simple", "Technical") if key in available}}
        signals[title] = {
            "depths": sorted(presentations.keys() - {"canonical"}),
            "citation": sorted(key for key, value in presentations.items()
                               if any(not attr.rstrip().endswith("/") for attr in SCAN.REF.findall(value))),
            "named_ref_reuse": sorted(key for key, value in presentations.items()
                                     if any(attr.rstrip().endswith("/") for attr in SCAN.REF.findall(value))),
            "mermaid": sorted(key for key, value in presentations.items() if MERMAID.search(value)),
        }
    def paired(row):
        return row["depths"] == ["Simple", "Technical"]
    orphans = [f"{parent}/{depth}" for parent, variants in sorted(depths.items()) if parent not in canon
               for depth in sorted(variants)]
    counts = {
        "main_source_paths": sum(roles.values()),
        "roles": dict(sorted(roles.items())),
        "subject_families": len(canon),
        "paired_families": sum(paired(row) for row in signals.values()),
        "simple_present": sum("Simple" in row["depths"] for row in signals.values()),
        "technical_present": sum("Technical" in row["depths"] for row in signals.values()),
        "neither_depth_present": sum(not row["depths"] for row in signals.values()),
        "any_inline_citation": sum(bool(row["citation"]) for row in signals.values()),
        "paired_both_inline_citation": sum(paired(row) and {"Simple", "Technical"} <= set(row["citation"]) for row in signals.values()),
        "any_mermaid_marker": sum(bool(row["mermaid"]) for row in signals.values()),
        "paired_both_mermaid_marker": sum(paired(row) and {"Simple", "Technical"} <= set(row["mermaid"]) for row in signals.values()),
        "orphan_reading_sources": len(orphans),
        "legacy_core_sources": sum("Core" in variants for variants in depths.values()),
    }
    assert counts["subject_families"] == roles["canonical_subject"]
    assert counts["subject_families"] == counts["neither_depth_present"] + counts["simple_present"] + counts["technical_present"] - counts["paired_families"]
    return {"counts": counts, "signals_by_family": signals, "orphan_reading_paths": orphans, "excluded_paths": excluded}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("head")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--details", action="store_true", help="Include exact path exclusions and family-level signals.")
    args = parser.parse_args()
    before_sha, before = snapshot(args.root, args.base)
    after_sha, after = snapshot(args.root, args.head)
    before, after = map(summarize, (before, after))
    old, new = before["counts"], after["counts"]
    old_subjects, new_subjects = set(before["signals_by_family"]), set(after["signals_by_family"])
    report = {
        "base": before_sha, "head": after_sha,
        "baseline": old, "draft": new,
        "change": {key: new[key] - old[key] for key in old if isinstance(old[key], int)},
        "added_subjects": sorted(new_subjects - old_subjects),
        "removed_subjects": sorted(old_subjects - new_subjects),
        "limits": [
            "Exact Git trees, not working copy, deployment, live wiki, or fixtures outside Main/.",
            "An authored nonredirect depth source counts as available in Git, not as a reader-facing render.",
            "A citation means literal ref body opener, not Cite expansion, locator validation, or claim support.",
            "Mermaid detection is source syntax only; other visual forms or transclusion can supply a visual.",
            "Reviewed navigation/Book Matter and slash-title overrides reflect this corpus; inspect unfamiliar nested paths before treating them as new subjects.",
        ],
    }
    if args.details:
        report["baseline_details"] = before
        report["draft_details"] = after
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
