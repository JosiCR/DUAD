"""Runs all the unit tests and writes a short report.

Usage:  python run_tests.py
Report: test-reports/test_report.md (plus the console summary)
"""

import os
import sys
import xml.etree.ElementTree as ElementTree
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pytest

PROJECT_DIRECTORY = Path(__file__).resolve().parent
REPORTS_DIRECTORY = PROJECT_DIRECTORY / "test-reports"
JUNIT_FILE = REPORTS_DIRECTORY / "junit.xml"
REPORT_FILE = REPORTS_DIRECTORY / "test_report.md"


def run_pytest():
    REPORTS_DIRECTORY.mkdir(exist_ok=True)
    return pytest.main([
        str(PROJECT_DIRECTORY / "tests"),
        "-q",
        "-p", "no:cacheprovider",
        f"--junitxml={JUNIT_FILE}",
    ])


def read_results():
    """Groups the JUnit XML results by test file."""
    tree = ElementTree.parse(JUNIT_FILE)
    files = defaultdict(lambda: {"passed": 0, "failed": 0, "errors": 0,
                                 "skipped": 0, "time": 0.0})
    failures = []

    for case in tree.iter("testcase"):
        # classname looks like "tests.test_products.TestCreateProduct"
        file_name = case.get("classname", "").split(".")[1] + ".py"
        stats = files[file_name]
        stats["time"] += float(case.get("time", 0))

        failure = case.find("failure")
        error = case.find("error")

        if failure is not None:
            stats["failed"] += 1
            failures.append((file_name, case.get("name"), failure.get("message", "")))
        elif error is not None:
            stats["errors"] += 1
            failures.append((file_name, case.get("name"), error.get("message", "")))
        elif case.find("skipped") is not None:
            stats["skipped"] += 1
        else:
            stats["passed"] += 1

    return dict(sorted(files.items())), failures


def build_report(files, failures):
    totals = {key: sum(stats[key] for stats in files.values())
              for key in ("passed", "failed", "errors", "skipped", "time")}
    total_tests = totals["passed"] + totals["failed"] + totals["errors"] + totals["skipped"]
    result = "PASSED" if totals["failed"] == 0 and totals["errors"] == 0 else "FAILED"

    lines = [
        "# Test report - Pet Store Backend",
        "",
        f"- Date: {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"- Result: **{result}**",
        f"- Tests: {total_tests} | Passed: {totals['passed']} | "
        f"Failed: {totals['failed']} | Errors: {totals['errors']} | "
        f"Skipped: {totals['skipped']}",
        f"- Duration: {totals['time']:.2f} s",
        "",
        "| Test file | Passed | Failed | Errors | Skipped | Time (s) |",
        "|---|---|---|---|---|---|",
    ]

    for file_name, stats in files.items():
        lines.append(
            f"| {file_name} | {stats['passed']} | {stats['failed']} | "
            f"{stats['errors']} | {stats['skipped']} | {stats['time']:.2f} |"
        )

    if failures:
        lines += ["", "## Failed tests", ""]
        for file_name, test_name, message in failures:
            lines.append(f"- `{file_name}::{test_name}`: {message.splitlines()[0] if message else ''}")

    return "\n".join(lines) + "\n", result


def main():
    os.chdir(PROJECT_DIRECTORY)
    exit_code = run_pytest()

    if not JUNIT_FILE.exists():
        print("The tests could not run. Check the error above.")
        return 1

    files, failures = read_results()
    report, result = build_report(files, failures)
    REPORT_FILE.write_text(report, encoding="utf-8")

    print("\n" + "=" * 70)
    print(report)
    print(f"Report saved in: {REPORT_FILE.relative_to(PROJECT_DIRECTORY)}")
    print("=" * 70)

    return int(exit_code)


if __name__ == "__main__":
    sys.exit(main())
