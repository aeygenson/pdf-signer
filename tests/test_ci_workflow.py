import re
from pathlib import Path


def test_ci_workflow_has_agreed_runners_and_permissions() -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    lines = {line.strip() for line in workflow.splitlines()}
    assert {
        "os: ubuntu-24.04",
        "os: windows-2025",
        "os: macos-15",
        "contents: read",
        "- main",
        "- 'harness/**'",
        "pull_request:",
        "workflow_dispatch:",
        "PDF_SIGNER_REQUIRE_LIBREOFFICE: '1'",
    } <= lines
    uses = [line for line in lines if line.startswith("uses:")]
    assert len(uses) == 3
    assert all(
        re.fullmatch(
            r"uses: actions/(checkout|setup-python|upload-artifact)@[0-9a-f]{40}(?: # .*|)$",
            line,
        )
        for line in uses
    )
    assert "macos-15-intel" not in workflow  # Apple Silicon only (user, 2026-11-30)
    assert "secrets." not in workflow
    assert "continue-on-error" not in workflow
