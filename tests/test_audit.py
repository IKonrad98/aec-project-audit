from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from audit import compare, report, rules, scanner
from audit.cli import main
from samples.generate_sample import generate


def make_project(root: Path, pid: str = "P-001", name: str = "Test Yard", kind: str = "office", docs=()) -> Path:
    folder = root / f"{pid}_test"
    folder.mkdir(parents=True)
    (folder / "project.json").write_text(
        json.dumps({"project_id": pid, "name": name, "type": kind}), encoding="utf-8"
    )
    for relative in docs:
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic placeholder", encoding="utf-8")
    return folder


def test_parse_document_name():
    assert rules.parse_document_name("PLAN_2024-03-01_r2.pdf") == rules.DocumentRef(
        "PLAN", date(2024, 3, 1), 2, "pdf"
    )
    assert rules.parse_document_name("plan.pdf") is None
    assert rules.parse_document_name("PLAN_2024-13-01_r1.pdf") is None
    assert rules.parse_document_name("PLAN_2024-01-01_r1.PDF") is None


def test_expected_docs_by_type():
    assert rules.expected_docs("office") == ("PLAN", "SPEC", "COST")
    assert rules.expected_docs("infrastructure") == ("PLAN", "SURVEY", "COST")
    with pytest.raises(ValueError):
        rules.expected_docs("spaceport")


def test_scanner_finds_projects_and_documents(tmp_path):
    make_project(tmp_path, docs=["design/PLAN_2024-01-01_r1.pdf"])
    make_project(tmp_path, pid="P-002", docs=["cost/COST_2024-02-01_r3.xlsx"])
    (tmp_path / "ignore_me").mkdir()
    projects = scanner.scan_root(tmp_path)
    assert [project.project_id for project in projects] == ["P-001", "P-002"]
    assert projects[1].latest("COST").revision == 3


def test_stale_revision_flagged(tmp_path):
    make_project(tmp_path, docs=["design/PLAN_2024-01-01_r1.pdf", "design/PLAN_2024-03-01_r2.pdf"])
    project = scanner.scan_root(tmp_path)[0]
    issues = rules.find_stale(project)
    assert len(issues) == 1
    assert issues[0].file == "design/PLAN_2024-01-01_r1.pdf"
    assert "superseded" in issues[0].detail


def test_missing_and_unrecognized_files(tmp_path):
    make_project(tmp_path, docs=["design/PLAN_2024-01-01_r1.pdf", "notes.txt"])
    project = scanner.scan_root(tmp_path)[0]
    assert {issue.doc for issue in rules.find_missing(project)} == {"SPEC", "COST"}
    assert [issue.file for issue in rules.find_unrecognized(project)] == ["notes.txt"]


def test_compare_published_list(tmp_path):
    make_project(
        tmp_path,
        docs=[
            "design/PLAN_2024-01-01_r2.pdf",
            "design/SPEC_2024-01-01_r1.docx",
            "cost/COST_2024-01-01_r1.xlsx",
        ],
    )
    projects = scanner.scan_root(tmp_path)
    published_path = tmp_path / "published.csv"
    published_path.write_text("project_id,doc,revision\nP-001,PLAN,1\nP-001,PERMIT,1\n", encoding="utf-8")
    issues = compare.compare(projects, compare.load_published(published_path))
    kinds = {(issue.doc, issue.kind) for issue in issues}
    assert ("PLAN", "NOT_PUBLISHED") in kinds
    assert ("SPEC", "NOT_PUBLISHED") in kinds
    assert ("PERMIT", "PUBLISHED_MISSING") in kinds


def test_report_workbook(tmp_path):
    make_project(tmp_path, docs=["design/PLAN_2024-01-01_r1.pdf"])
    projects = scanner.scan_root(tmp_path)
    issues = rules.find_missing(projects[0])
    out = report.write_report(projects, issues, tmp_path / "out" / "report.xlsx")
    assert out.is_file()
    workbook = load_workbook(out)
    assert workbook.sheetnames == ["Summary", "Issues"]
    header = [cell.value for cell in workbook["Issues"][1]]
    assert header[:5] == ["Project ID", "Project", "Document", "Issue", "Severity"]
    assert workbook["Issues"].max_row == 1 + len(issues)


def test_report_contains_disclaimer(tmp_path):
    make_project(tmp_path, docs=["design/PLAN_2024-01-01_r1.pdf"])
    projects = scanner.scan_root(tmp_path)
    out = report.write_report(projects, [], tmp_path / "report.xlsx")
    values = [cell.value for row in load_workbook(out)["Summary"].iter_rows() for cell in row]
    assert any("fictional" in str(value) for value in values)


def test_generator_is_deterministic(tmp_path):
    generate(tmp_path / "a", tmp_path / "a.csv", seed=11)
    generate(tmp_path / "b", tmp_path / "b.csv", seed=11)

    def listing(root: Path):
        return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())

    assert listing(tmp_path / "a") == listing(tmp_path / "b")
    assert (tmp_path / "a.csv").read_text(encoding="utf-8") == (tmp_path / "b.csv").read_text(encoding="utf-8")


def test_generator_and_cli_end_to_end(tmp_path):
    projects_dir = tmp_path / "projects"
    published = tmp_path / "published.csv"
    generate(projects_dir, published, seed=7)
    assert len(list(projects_dir.glob("*/project.json"))) == 12
    out = tmp_path / "out" / "report.xlsx"
    args = ["--root", str(projects_dir), "--published", str(published), "--out", str(out), "--quiet"]
    assert main(args) == 0
    assert out.is_file()
    assert load_workbook(out)["Summary"]["B4"].value == 12
