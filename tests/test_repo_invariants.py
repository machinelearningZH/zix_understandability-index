import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")


def test_github_actions_are_pinned_to_full_commit_shas() -> None:
    workflows_dir = REPO_ROOT / ".github" / "workflows"
    if not workflows_dir.is_dir():
        pytest.skip("Workflow directory not present in test environment.")

    unpinned: list[str] = []
    workflow_files = sorted((*workflows_dir.glob("*.yml"), *workflows_dir.glob("*.yaml")))
    for workflow in workflow_files:
        for line_no, line in enumerate(workflow.read_text(encoding="utf-8").splitlines(), start=1):
            match = USES_RE.match(line)
            if not match:
                continue
            ref = match.group(1)
            if ref.startswith("./"):
                continue
            _, _, version = ref.partition("@")
            if not COMMIT_SHA_RE.match(version):
                unpinned.append(f"{workflow.name}:{line_no} ({ref})")

    assert not unpinned, f"Unpinned GitHub Actions: {', '.join(unpinned)}"


def test_uv_exclude_newer_is_configured() -> None:
    pyproject_path = REPO_ROOT / "pyproject.toml"
    if not pyproject_path.is_file():
        pytest.skip("pyproject.toml not present in test environment.")

    config = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    assert config["tool"]["uv"]["exclude-newer"] == "7 days"


def test_importing_zix_does_not_eagerly_load_models_or_spacy() -> None:
    code = (
        "import zix; "
        "from zix import get_cefr, get_zix; "
        "from zix._text import _load_vocab_tables; "
        "from zix.understandability import _load_model_artifacts, _load_nlp_pipeline; "
        "assert _load_vocab_tables.cache_info().currsize == 0; "
        "assert _load_model_artifacts.cache_info().currsize == 0; "
        "assert _load_nlp_pipeline.cache_info().currsize == 0; "
        "assert get_cefr(4.0) == 'A1'"
    )
    result = subprocess.run(  # noqa: S603 - fixed local python executable and static test snippet
        [sys.executable, "-c", code],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
