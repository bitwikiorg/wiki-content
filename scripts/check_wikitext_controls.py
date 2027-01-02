#!/usr/bin/env python3
"""Find invisible control characters in changed .mediawiki Git blobs."""

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNEXPECTED = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def scan(path, text):
    for number, line in enumerate(text.split("\n"), 1):
        for match in UNEXPECTED.finditer(line):
            yield {"path": path, "line": number, "column": match.start() + 1,
                   "character": f"U+{ord(match[0]):04X}"}


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def resolve(root, name):
    return git(root, "rev-parse", "--verify", "--end-of-options", name + "^{commit}").decode().strip()


def report(root, base, head):
    if (base is None) != (head is None):
        raise ValueError("provide both base and head, or neither for the staged index")
    if base is not None:
        base, head = resolve(root, base), resolve(root, head)
    revisions = ["--cached"] if base is None else [base, head]
    files = git(root, "diff", "--name-only", "--diff-filter=ACMR", "-z", *revisions, "--").decode().split("\0")
    files = [p for p in files if p.endswith(".mediawiki")]
    bad = []
    for path in files:
        bad.extend(scan(path, git(root, "show", (head or "") + ":" + path).decode()))
    return {"base": base, "head": head, "scan": "index" if head is None else "git-commit",
            "changed_wikitext_files": len(files), "findings": bad}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", nargs="?")
    parser.add_argument("head", nargs="?")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        result = report(args.root, args.base, args.head)
    except (ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
