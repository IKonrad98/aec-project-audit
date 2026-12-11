"""Compare local documents with an externally published document list."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .rules import Issue, make_issue


@dataclass(frozen=True)
class Published:
    project_id: str
    doc: str
    revision: int


def load_published(path: Path) -> list[Published]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"project_id", "doc", "revision"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"published list lacks columns: {', '.join(sorted(missing))}")
        try:
            return [
                Published(row["project_id"].strip(), row["doc"].strip(), int(row["revision"]))
                for row in reader
            ]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid published row: {exc}") from exc


def compare(projects, published: list[Published]) -> list[Issue]:
    """Flag local documents missing from the list and listed documents absent locally."""
    issues: list[Issue] = []
    by_project = {project.project_id: project for project in projects}
    checked: set[tuple[str, str]] = set()

    for project in projects:
        for doc in sorted({ref.doc for ref in project.documents}):
            latest = project.latest(doc)
            assert latest is not None
            revisions = [
                entry.revision
                for entry in published
                if entry.project_id == project.project_id and entry.doc == doc
            ]
            checked.add((project.project_id, doc))
            latest_published = max(revisions) if revisions else None
            if latest_published is None:
                detail = f"local {latest.label} has no published entry"
                issues.append(make_issue(project, doc, "NOT_PUBLISHED", detail, latest.file))
            elif latest_published < latest.revision:
                detail = f"local r{latest.revision}, latest published r{latest_published}"
                issues.append(make_issue(project, doc, "NOT_PUBLISHED", detail, latest.file))
            elif latest_published > latest.revision:
                detail = f"published r{latest_published} is newer than local r{latest.revision}"
                issues.append(make_issue(project, doc, "PUBLISHED_MISSING", detail, latest.file))

    seen: set[tuple[str, str]] = set()
    for entry in published:
        key = (entry.project_id, entry.doc)
        if key in checked or key in seen:
            continue
        seen.add(key)
        project = by_project.get(entry.project_id)
        if project:
            detail = f"published r{entry.revision} has no local document"
            issues.append(make_issue(project, entry.doc, "PUBLISHED_MISSING", detail))
        else:
            issues.append(
                Issue(
                    entry.project_id,
                    "(unknown)",
                    entry.doc,
                    "PUBLISHED_MISSING",
                    f"published r{entry.revision} points to an unknown project",
                )
            )
    return issues
