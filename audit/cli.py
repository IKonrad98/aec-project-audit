"""Command line interface for the synthetic project audit."""

from __future__ import annotations

import argparse
from pathlib import Path

from .compare import compare, load_published
from .report import write_report
from .rules import KIND_LABELS, find_missing, find_stale, find_unrecognized
from .scanner import scan_root


def collect_issues(projects, published):
    issues = []
    for project in projects:
        issues.extend(find_missing(project))
        issues.extend(find_stale(project))
        issues.extend(find_unrecognized(project))
    issues.extend(compare(projects, published))
    return issues


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audit", description="Audit synthetic AEC project folders and write an Excel report."
    )
    parser.add_argument("--root", type=Path, required=True, help="folder containing project directories")
    parser.add_argument("--published", type=Path, required=True, help="CSV with published documents")
    parser.add_argument(
        "--out", type=Path, default=Path("out/report.xlsx"), help="report path (default: out/report.xlsx)"
    )
    parser.add_argument("--quiet", action="store_true", help="do not print the summary")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        projects = scan_root(args.root)
        published = load_published(args.published)
        issues = collect_issues(projects, published)
        out_path = write_report(projects, issues, args.out)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}")
        return 2

    if not args.quiet:
        documents = sum(len(project.documents) for project in projects)
        print(f"scanned {len(projects)} projects, {documents} documents")
        for kind, label in KIND_LABELS.items():
            print(f"  {label:<28} {sum(1 for issue in issues if issue.kind == kind):>3}")
        print(f"report: {out_path}")
    return 0
