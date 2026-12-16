import os
import subprocess
from pathlib import Path

import pytest

# Path to the hook script relative to this test file
HOOK_SCRIPT = (
    Path(__file__).parents[1]
    / "pre_commit_hooks"
    / "add_jira_issue_key_to_commit_msg.sh"
).resolve()
PROJECT_KEYS = ["JIRA", "PROJ"]


@pytest.fixture
def git_repo(tmp_path):
    """Fixture to create a temporary git repo with a configured user."""
    subprocess.run(
        ["git", "init"],
        cwd=tmp_path,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["git", "config", "user.email", "you@example.com"],
        cwd=tmp_path,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["git", "config", "user.name", "Your Name"],
        cwd=tmp_path,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # Create valid HEAD
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "Initial"],
        cwd=tmp_path,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Ensure hook is executable
    if HOOK_SCRIPT.exists():
        os.chmod(HOOK_SCRIPT, 0o755)
    else:
        pytest.fail(f"Hook script not found at {HOOK_SCRIPT}")

    return tmp_path


@pytest.mark.parametrize(
    "branch,original_msg,expected_msg",
    [
        # add key
        ("master", "feat: simple", "NO-ISSUE: feat: simple"),
        ("JIRA-123-feature", "feat: foo", "JIRA-123: feat: foo"),
        # ignore if key already exists
        ("master", "NO-ISSUE: feat: simple", "NO-ISSUE: feat: simple"),
        ("JIRA-123-feature", "JIRA-123: feat: foo", "JIRA-123: feat: foo"),
        # change key
        ("master", "JIRA-123: feat: manual", "NO-ISSUE: feat: manual"),
        ("JIRA-123-feature", "PROJ-456: feat: foo", "JIRA-123: feat: foo"),
        ("JIRA-123-feature", "NO-ISSUE: feat: foo", "JIRA-123: feat: foo"),
        # lowercase branch
        ("jira-123-feature", "feat: foo", "JIRA-123: feat: foo"),
        ("Jira-123-feature", "feat: foo", "JIRA-123: feat: foo"),
        ("feature/jira-123", "feat: foo", "NO-ISSUE: feat: foo"),
        # lowercase key in message
        ("jira-123-feature", "jira-123: feat: foo", "JIRA-123: feat: foo"),
        ("JIRA-123-feature", "proj-456: feat: foo", "JIRA-123: feat: foo"),
        ("master", "no-issue: feat: foo", "NO-ISSUE: feat: foo"),
        # only first line
        ("JIRA-123-feature", "feat: foo\n\njira-1: body", "JIRA-123: feat: foo\n\njira-1: body"),
    ],
)
def test_jira_hook(git_repo, branch, original_msg, expected_msg):
    # Checkout branch
    subprocess.run(
        ["git", "checkout", "-B", branch],
        cwd=git_repo,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Create commit message file
    msg_file = git_repo / "COMMIT_EDITMSG"
    msg_file.write_text(original_msg)

    # Build args
    args = [str(HOOK_SCRIPT), str(msg_file)]
    for key in PROJECT_KEYS:
        args.extend(["-k", key])
    args.append("--enable-no-issue")

    # Run hook
    # Capture stderr for debugging if assertion fails
    result = subprocess.run(
        args,
        cwd=git_repo,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )

    if result.returncode != 0:
        pytest.fail(f"Hook failed with {result.returncode}\nStderr: {result.stderr}")

    final_msg = msg_file.read_text().strip()
    assert final_msg == expected_msg.strip(), f"Stderr: {result.stderr}"


def test_jira_hook_uses_rebase_branch_name_when_head_is_detached(git_repo):
    subprocess.run(
        ["git", "checkout", "-b", "MAF-1234-feature"],
        cwd=git_repo,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["git", "checkout", "--detach"],
        cwd=git_repo,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    git_dir = subprocess.run(
        ["git", "rev-parse", "--git-dir"],
        cwd=git_repo,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    ).stdout.strip()
    rebase_merge_dir = git_repo / git_dir / "rebase-merge"
    rebase_merge_dir.mkdir(parents=True)
    (rebase_merge_dir / "head-name").write_text("refs/heads/MAF-1234-feature")

    msg_file = git_repo / "COMMIT_EDITMSG"
    msg_file.write_text("MAF-1234: feat: keep me")

    args = [str(HOOK_SCRIPT), str(msg_file), "-k", "MAF", "--enable-no-issue"]
    result = subprocess.run(
        args,
        cwd=git_repo,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )

    if result.returncode != 0:
        pytest.fail(f"Hook failed with {result.returncode}\nStderr: {result.stderr}")

    final_msg = msg_file.read_text().strip()
    assert final_msg == "MAF-1234: feat: keep me", f"Stderr: {result.stderr}"


def test_jira_hook_accepts_lowercase_project_key_option(git_repo):
    subprocess.run(
        ["git", "checkout", "-b", "maf-1234-feature"],
        cwd=git_repo,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    msg_file = git_repo / "COMMIT_EDITMSG"
    msg_file.write_text("MAF-1: feat: foo")

    args = [str(HOOK_SCRIPT), str(msg_file), "-k", "maf"]
    result = subprocess.run(
        args,
        cwd=git_repo,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )

    if result.returncode != 0:
        pytest.fail(f"Hook failed with {result.returncode}\nStderr: {result.stderr}")

    final_msg = msg_file.read_text().strip()
    assert final_msg == "MAF-1234: feat: foo", f"Stderr: {result.stderr}"


@pytest.mark.parametrize("original_msg", ["NO-ISSUE: feat: foo", "no-issue: feat: foo"])
def test_jira_hook_replaces_no_issue_without_project_keys(git_repo, original_msg):
    msg_file = git_repo / "COMMIT_EDITMSG"
    msg_file.write_text(original_msg)

    args = [str(HOOK_SCRIPT), str(msg_file), "--enable-no-issue"]
    result = subprocess.run(
        args,
        cwd=git_repo,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )

    if result.returncode != 0:
        pytest.fail(f"Hook failed with {result.returncode}\nStderr: {result.stderr}")

    final_msg = msg_file.read_text().strip()
    assert final_msg == "NO-ISSUE: feat: foo", f"Stderr: {result.stderr}"


def run_hook(cwd, *args):
    return subprocess.run(
        [str(HOOK_SCRIPT), *map(str, args)],
        cwd=cwd,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "options_before,options_after",
    [
        # pre-commit and prek pass args before the message file
        (["--key", "MAF", "--enable-no-issue"], []),
        (["--enable-no-issue", "--key", "MAF"], []),
        (["--key=MAF", "-n"], []),
        (["-kMAF", "-n"], []),
        # git passes the commit source and SHA after the message file
        (["-k", "MAF"], ["message", "abc123"]),
        (["-k", "MAF", "--"], []),
    ],
)
def test_jira_hook_argument_order(git_repo, options_before, options_after):
    subprocess.run(
        ["git", "checkout", "-b", "MAF-1234-feature"],
        cwd=git_repo,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    msg_file = git_repo / "COMMIT_EDITMSG"
    msg_file.write_text("feat: foo")

    result = run_hook(git_repo, *options_before, msg_file, *options_after)

    assert result.returncode == 0, f"Stderr: {result.stderr}"
    assert msg_file.read_text().strip() == "MAF-1234: feat: foo"


def test_jira_hook_preserves_backslashes(git_repo):
    msg_file = git_repo / "COMMIT_EDITMSG"
    original_msg = "feat: foo \\c\n\npath C:\\new\\temp, regex \\d+\\n\\t"
    msg_file.write_text(original_msg)

    result = run_hook(git_repo, "--enable-no-issue", msg_file)

    assert result.returncode == 0, f"Stderr: {result.stderr}"
    assert msg_file.read_text() == f"NO-ISSUE: {original_msg}\n"


def test_jira_hook_accepts_message_file_path_with_spaces(git_repo):
    msg_dir = git_repo / "dir with spaces"
    msg_dir.mkdir()
    msg_file = msg_dir / "COMMIT_EDITMSG"
    msg_file.write_text("feat: foo")

    result = run_hook(git_repo, "--key", "MAF", "--enable-no-issue", msg_file)

    assert result.returncode == 0, f"Stderr: {result.stderr}"
    assert msg_file.read_text().strip() == "NO-ISSUE: feat: foo"


@pytest.mark.parametrize(
    "args,error",
    [
        (["--unknown", "COMMIT_EDITMSG"], "unrecognized option '--unknown'"),
        (["COMMIT_EDITMSG", "--key"], "option '--key' requires an argument"),
        (["--enable-no-issue"], "missing commit message file"),
    ],
)
def test_jira_hook_rejects_invalid_arguments(git_repo, args, error):
    (git_repo / "COMMIT_EDITMSG").write_text("feat: foo")

    result = run_hook(git_repo, *args)

    assert result.returncode != 0
    assert error in result.stderr
    assert (git_repo / "COMMIT_EDITMSG").read_text() == "feat: foo"
