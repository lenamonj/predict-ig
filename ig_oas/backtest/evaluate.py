"""The once-only guard for report scripts whose test section may be written a single time."""
from pathlib import Path


def once_only_check(mode: str, report: Path, default_report: Path, header: str) -> str | None:
    """Refusal message for a report script whose test section is written once, or None when the run may proceed.

    dev: must not overwrite a report that already holds the test section (a rerun goes to another name).
    test: only the default report, and only while it has no test section yet.
    """
    if mode == "dev":
        if report.exists() and header in report.read_text(encoding="utf-8"):
            return f"{report.name} holds the once-only test section; write a rerun to another name"
        return None
    if report != default_report:
        return f"the test sample is scored once, into {default_report.name}; no other report name is allowed"
    if default_report.exists() and header in default_report.read_text(encoding="utf-8"):
        return "the test section already exists; the test sample is scored once"
    return None
