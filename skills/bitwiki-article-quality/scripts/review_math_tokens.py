#!/usr/bin/env python3
"""Flag a few observed lost-backslash patterns for human review only."""
import argparse
import json
import re
from pathlib import Path

MATH = re.compile(r"<math(?:\s[^>]*)?>([\s\S]*?)</math>")
WATCH = re.compile(
    r"(?<=[A-Z0-9_})])mid(?=\s+[A-Z\\])"
    r"|(?<=[0-9})\]])approx(?=\s*[+-]?\d)"
    r"|(?<![A-Za-z\\])hat(?=\s+[A-Z]\b)"
    r"|(?<![A-Za-z\\])operatorname(?=\*?\s*\{)"
    r"|(?<=[0-9})\]])le(?=\s+[A-Za-z](?:_|\b))"
)

def review(source):
    """Return (line number, token) pairs; counting alone does not assess meaning."""
    return [
        {"line": source.count("\n", 0, math.start(1) + token.start()) + 1,
         "token": token.group()}
        for math in MATH.finditer(source)
        for token in WATCH.finditer(math.group(1))
    ]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    reports = []
    for path in parser.parse_args().paths:
        reports.extend({"path": str(path), **row} for row in review(path.read_text(encoding="utf-8")))
    print(json.dumps({"review_only": True, "warnings": reports}, ensure_ascii=False))

if __name__ == "__main__":
    main()
