"""Document naming rules, expected deliverables and the issue model."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

NAME_RE = re.compile(
    r"^(?P<doc>[A-Z][A-Z0-9]*)_(?P<date>\d{4}-\d{2}-\d{2})_r(?P<rev>\d+)\.(?P<ext>[a-z0-9]+)$"
)

EXPECTED = {
    "office": ("PLAN", "SPEC", "COST"),
    "residential": ("PLAN", "SPEC", "PERMIT"),
    "infrastructure": ("PLAN", "SURVEY", "COST"),
}

DOC_LABELS = {
    "PLAN": "drawing set",
    "SPEC": "specification",
    "COST": "cost estimate",
    "PERMIT": "permit package",
    "SURVEY": "survey report",
    "ASBUILT": "as-built set",
}

KIND_LABELS = {
    "MISSING_REQUIRED": "Missing required document",
    "STALE_VERSION": "Stale version",
    "NOT_PUBLISHED": "Not in published list",
    "PUBLISHED_MISSING": "Published, no local file",
    "UNRECOGNIZED_FILE": "Unrecognized file name",
}

SEVERITY = {
    "MISSING_REQUIRED": "high",
    "PUBLISHED_MISSING": "high",
    "STALE_VERSION": "medium",
    "NOT_PUBLISHED": "medium",
    "UNRECOGNIZED_FILE": "low",
}


@dataclass(frozen=True)
class DocumentRef:
    doc: str
    released: date
    revision: int
    ext: str
    file: str = ""

    @property
    def label(self) -> str:
        return f"{self.doc} {self.released.isoformat()} r{self.revision}"


@dataclass(frozen=True)
class Issue:
    project_id: str
    project_name: str
    doc: str
    kind: str
    detail: str
    file: str = ""

    @property
    def severity(self) -> str:
        return SEVERITY[self.kind]


def make_issue(project, doc: str, kind: str, detail: str, file: str = "") -> Issue:
    return Issue(project.project_id, project.name, doc, kind, detail, file)


def parse_document_name(name: str) -> DocumentRef | None:
    """Parse ``DOC_YYYY-MM-DD_rN.ext``; return ``None`` when the name does not match."""
    match = NAME_RE.match(name)
    if not match:
        return None
    try:
        released = date.fromisoformat(match["date"])
    except ValueError:
        return None
    return DocumentRef(match["doc"], released, int(match["rev"]), match["ext"])


def expected_docs(project_type: str) -> tuple[str, ...]:
    try:
        return EXPECTED[project_type]
    except KeyError:
        raise ValueError(f"unknown project type: {project_type}") from None


def find_missing(project) -> list[Issue]:
    present = {ref.doc for ref in project.documents}
    return [
        make_issue(project, doc, "MISSING_REQUIRED", f"required {DOC_LABELS.get(doc, doc)} is absent")
        for doc in expected_docs(project.project_type)
        if doc not in present
    ]


def find_stale(project) -> list[Issue]:
    issues = []
    for doc in sorted({ref.doc for ref in project.documents}):
        versions = sorted(
            (ref for ref in project.documents if ref.doc == doc),
            key=lambda ref: (ref.released, ref.revision, ref.file),
        )
        newest = versions[-1]
        for old in versions[:-1]:
            detail = f"{old.label} superseded by {newest.label}"
            issues.append(make_issue(project, doc, "STALE_VERSION", detail, old.file))
    return issues


def find_unrecognized(project) -> list[Issue]:
    recognized = {ref.file for ref in project.documents}
    detail = "name does not match DOC_YYYY-MM-DD_rN.ext"
    return [
        make_issue(project, "-", "UNRECOGNIZED_FILE", detail, file)
        for file in project.files
        if file not in recognized
    ]
