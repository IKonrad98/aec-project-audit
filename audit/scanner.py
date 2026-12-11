"""Filesystem scanner for a folder of synthetic AEC projects."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from .rules import DocumentRef, parse_document_name


@dataclass
class Project:
    project_id: str
    name: str
    project_type: str
    path: Path
    documents: list[DocumentRef] = field(default_factory=list)
    files: list[str] = field(default_factory=list)

    def latest(self, doc: str) -> DocumentRef | None:
        matches = [ref for ref in self.documents if ref.doc == doc]
        return max(matches, key=lambda ref: (ref.released, ref.revision), default=None)


def _read_meta(folder: Path) -> dict:
    meta_path = folder / "project.json"
    if not meta_path.is_file():
        raise ValueError(f"missing project.json in {folder.name}")
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid project.json in {folder.name}: {exc}") from exc
    for key in ("project_id", "name", "type"):
        if key not in meta:
            raise ValueError(f"project.json in {folder.name} has no '{key}'")
    return meta


def scan_project(folder: Path) -> Project:
    meta = _read_meta(folder)
    project = Project(
        project_id=str(meta["project_id"]),
        name=str(meta["name"]),
        project_type=str(meta["type"]),
        path=folder,
    )
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.name.startswith(".") or path.name == "project.json":
            continue
        relative = path.relative_to(folder).as_posix()
        project.files.append(relative)
        ref = parse_document_name(path.name)
        if ref is not None:
            project.documents.append(replace(ref, file=relative))
    return project


def scan_root(root: Path) -> list[Project]:
    if not root.is_dir():
        raise ValueError(f"root is not a directory: {root}")
    return [
        scan_project(folder)
        for folder in sorted(root.iterdir())
        if folder.is_dir() and (folder / "project.json").is_file()
    ]
