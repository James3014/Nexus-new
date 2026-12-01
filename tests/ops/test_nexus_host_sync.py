"""Tests for content-addressed multi-host Nexus software generation sync."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOST_SYNC = ROOT / "scripts" / "ops" / "nexus-host-sync"
MANIFEST = ROOT / "scripts" / "ops" / "nexus-host-runtime-manifest.json"
DISPATCH = ROOT / "scripts" / "ops" / "nexus-agy-dispatch"
DISPATCH_INSTALLER = ROOT / "scripts" / "ops" / "install_nexus_agy_dispatch.sh"
QUOTA = ROOT / "scripts" / "ops" / "nexus-agy-quota"
QUOTA_INSTALLER = ROOT / "scripts" / "ops" / "install_nexus_agy_quota.sh"
AGY_REVIEW = ROOT / "scripts" / "ops" / "nexus-agy-review"
AGY_REVIEW_CANARY = ROOT / "scripts" / "ops" / "nexus-agy-review-canary"
AGY_REVIEWER_RUNTIME = ROOT / "nexus" / "services" / "agy_reviewer_runtime.py"
AGY_REVIEWER_PROFILES = ROOT / "nexus" / "services" / "agy_reviewer_profiles.py"
AGY_REVIEWER_CANARY = ROOT / "nexus" / "services" / "agy_reviewer_canary.py"
WORKFLOW_DOCTOR = ROOT / "scripts" / "ops" / "nexus-workflow-doctor"
WORKFLOW_DOCTOR_INSTALLER = ROOT / "scripts" / "ops" / "install_nexus_workflow_doctor.sh"
CANONICAL_SOURCE_ROOT = ROOT / "nexus" / "orchestrator" / "canonical_source_root.py"
EXTERNAL_DISPATCH = ROOT / "scripts" / "ops" / "nexus-external-worker-dispatch"
EXTERNAL_DISPATCH_INSTALLER = ROOT / "scripts" / "ops" / "install_nexus_external_worker_dispatch.sh"
GROK_ACCOUNTS = ROOT / "scripts" / "ops" / "nexus-grok-accounts"
HCOM_AGY_SAFE = ROOT / "scripts" / "ops" / "nexus-hcom-agy-safe"
DSH_WORKFLOW = ROOT / "scripts" / "ops" / "nexus-dsh-workflow"
EXACT_BASE_TOOL_GATE = ROOT / "scripts" / "ops" / "exact_base_tool_gate.py"
CORE_ISSUE_CHECK_LOCAL = ROOT / "scripts" / "ops" / "nexus-core-issue-check-local"
DSH_AGY_ADAPTER = ROOT / "scripts" / "ops" / "dsh-agy-adapter"
DSH_AGY_ADAPTER_INDEX = DSH_AGY_ADAPTER / "index.js"
DSH_AGY_ADAPTER_PACKAGE = DSH_AGY_ADAPTER / "package.json"
HERMES_CONTROLLER_GUARD = ROOT / "scripts" / "ops" / "nexus-hermes-controller-guard"
HERMES_CONTINUATION_CONTROLLER = ROOT / "scripts" / "ops" / "nexus-hermes-continuation-controller"
HERMES_CORE_COMPLETION = ROOT / "scripts" / "ops" / "nexus-hermes-core-completion"
HERMES_LAUNCHD = ROOT / "scripts" / "ops" / "nexus-hermes-launchd"
HERMES_OBSERVE_POLICY = ROOT / "scripts" / "ops" / "nexus-hermes-soak-observe-policy.json"
HERMES_LAUNCHD = ROOT / "scripts" / "ops" / "nexus-hermes-launchd"
ENGINE_INIT = ROOT / "nexus" / "engine" / "__init__.py"
UNTRUSTED_TREE_CLEANUP = ROOT / "nexus" / "engine" / "untrusted_tree_cleanup.py"
MANAGER_SHA = "4c0e326fc72ea98f9d6d80957055a4e8a2d7387f681dea903f2a072942d2e31c"
LAUNCHD_INSTALLER = ROOT / "scripts" / "ops" / "install_nexus_host_sync_launchd.sh"
BOOTSTRAP_INSTALLER = ROOT / "scripts" / "ops" / "install_nexus_host_sync.sh"

_EXECUTORS_RUNTIME_PATHS = (
    "nexus/executors/__init__.py",
    "nexus/executors/agy_dispatch_boundary.py",
    "nexus/executors/cli_worker.py",
    "nexus/executors/agy_write_admission.py",
    "nexus/executors/exec_policy.py",
)


def _run(
    argv: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _git(repo: Path, *args: str) -> str:
    proc = _run(["git", "-C", str(repo), *args])
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def _write_fake_manager(
    path: Path,
    *,
    version: str = "0.2.1",
    module_integrity: str = "VERIFIED",
) -> None:
    payload = json.dumps({
        "version": version,
        "archive_sha256": MANAGER_SHA,
        "module_integrity": module_integrity,
    })
    path.write_text(f"#!/bin/sh\nprintf '%s\\n' '{payload}'\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _make_source_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "source"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "host-sync-test@example.invalid")
    _git(repo, "config", "user.name", "Host Sync Test")
    _git(repo, "remote", "add", "origin", "https://github.com/James3014/Nexus-new.git")

    for source, relative in [
        (HOST_SYNC, "scripts/ops/nexus-host-sync"),
        (MANIFEST, "scripts/ops/nexus-host-runtime-manifest.json"),
        (DISPATCH, "scripts/ops/nexus-agy-dispatch"),
        (DISPATCH_INSTALLER, "scripts/ops/install_nexus_agy_dispatch.sh"),
        (QUOTA, "scripts/ops/nexus-agy-quota"),
        (QUOTA_INSTALLER, "scripts/ops/install_nexus_agy_quota.sh"),
        (AGY_REVIEW, "scripts/ops/nexus-agy-review"),
        (AGY_REVIEW_CANARY, "scripts/ops/nexus-agy-review-canary"),
        (AGY_REVIEWER_RUNTIME, "nexus/services/agy_reviewer_runtime.py"),
        (AGY_REVIEWER_PROFILES, "nexus/services/agy_reviewer_profiles.py"),
        (AGY_REVIEWER_CANARY, "nexus/services/agy_reviewer_canary.py"),
        (WORKFLOW_DOCTOR, "scripts/ops/nexus-workflow-doctor"),
        (
            WORKFLOW_DOCTOR_INSTALLER,
            "scripts/ops/install_nexus_workflow_doctor.sh",
        ),
        (EXTERNAL_DISPATCH, "scripts/ops/nexus-external-worker-dispatch"),
        (GROK_ACCOUNTS, "scripts/ops/nexus-grok-accounts"),
        (HCOM_AGY_SAFE, "scripts/ops/nexus-hcom-agy-safe"),
        (DSH_WORKFLOW, "scripts/ops/nexus-dsh-workflow"),
        (EXACT_BASE_TOOL_GATE, "scripts/ops/exact_base_tool_gate.py"),
        (CORE_ISSUE_CHECK_LOCAL, "scripts/ops/nexus-core-issue-check-local"),
        (DSH_AGY_ADAPTER_INDEX, "scripts/ops/dsh-agy-adapter/index.js"),
        (DSH_AGY_ADAPTER_PACKAGE, "scripts/ops/dsh-agy-adapter/package.json"),
        (
            HERMES_CONTROLLER_GUARD,
            "scripts/ops/nexus-hermes-controller-guard",
        ),
        (
            HERMES_CONTINUATION_CONTROLLER,
            "scripts/ops/nexus-hermes-continuation-controller",
        ),
        (HERMES_CORE_COMPLETION, "scripts/ops/nexus-hermes-core-completion"),
        (HERMES_LAUNCHD, "scripts/ops/nexus-hermes-launchd"),
        (HERMES_OBSERVE_POLICY, "scripts/ops/nexus-hermes-soak-observe-policy.json"),
        (HERMES_LAUNCHD, "scripts/ops/nexus-hermes-launchd"),
        (
            EXTERNAL_DISPATCH_INSTALLER,
            "scripts/ops/install_nexus_external_worker_dispatch.sh",
        ),
        (ROOT / "nexus/services/agy_account_pool.py", "nexus/services/agy_account_pool.py"),
        (
            ROOT / "nexus/services/external_account_pool.py",
            "nexus/services/external_account_pool.py",
        ),
        (
            ROOT / "nexus/services/agy_failure_signals.py",
            "nexus/services/agy_failure_signals.py",
        ),
        (
            ROOT / "nexus/services/agy_operation_journal.py",
            "nexus/services/agy_operation_journal.py",
        ),
        (
            ROOT / "nexus/services/direct_operation_journal.py",
            "nexus/services/direct_operation_journal.py",
        ),
        (
            ROOT / "nexus/services/workflow_doctor.py",
            "nexus/services/workflow_doctor.py",
        ),
        (ENGINE_INIT, "nexus/engine/__init__.py"),
        (UNTRUSTED_TREE_CLEANUP, "nexus/engine/untrusted_tree_cleanup.py"),
        *[(ROOT / rel, rel) for rel in _EXECUTORS_RUNTIME_PATHS],
        # #3052: cli_worker kills its process group through nexus.core.argv_command
        (ROOT / "nexus/core/__init__.py", "nexus/core/__init__.py"),
        (ROOT / "nexus/core/argv_command.py", "nexus/core/argv_command.py"),
        # the operation journal runs git through nexus.core.hardened_git
        (ROOT / "nexus/core/hardened_git.py", "nexus/core/hardened_git.py"),
        # #3181: agy_dispatch_boundary writes through nexus.core.contained_write
        (ROOT / "nexus/core/contained_write.py", "nexus/core/contained_write.py"),
        (ROOT / "nexus/executors/codex_run_boundary.py", "nexus/executors/codex_run_boundary.py"),
        # #2884: the --run-as-user boundary, its wrapper and the manual installer
        (ROOT / "nexus/executors/agy_worker_account.py", "nexus/executors/agy_worker_account.py"),
        (ROOT / "scripts/ops/agy-worker-exec", "scripts/ops/agy-worker-exec"),
        (ROOT / "scripts/ops/install_agy_worker_exec.sh", "scripts/ops/install_agy_worker_exec.sh"),
        (
            CANONICAL_SOURCE_ROOT,
            "nexus/orchestrator/canonical_source_root.py",
        ),
        (
            ROOT / "nexus/services/external_worker_runtime.py",
            "nexus/services/external_worker_runtime.py",
        ),
        (
            ROOT / "nexus/services/claude_account_pool.py",
            "nexus/services/claude_account_pool.py",
        ),
        (
            ROOT / "nexus/services/grok_account_pool.py",
            "nexus/services/grok_account_pool.py",
        ),
    ]:
        dest = repo / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)

    (repo / "README.md").write_text("unrelated source\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "generation one")
    return repo


def _invoke(
    source_repo: Path,
    runtime_root: Path,
    manager_python: Path,
    dispatch_target: Path,
    sync_target: Path,
    command: str,
    *,
    revision: str | None = None,
    desired_bundle: str | None = None,
    canonical_source_root: Path | None = None,
    dsh_agy_adapter_target: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    quota_target = dispatch_target.parent / "nexus-agy-quota"
    workflow_doctor_target = dispatch_target.parent / "nexus-workflow-doctor"
    external_dispatch_target = dispatch_target.parent / "nexus-external-worker-dispatch"
    grok_accounts_target = dispatch_target.parent / "nexus-grok-accounts"
    argv = [
        sys.executable,
        str(HOST_SYNC),
        "--runtime-root",
        str(runtime_root),
        "--dispatch-target",
        str(dispatch_target),
        "--quota-target",
        str(quota_target),
        "--workflow-doctor-target",
        str(workflow_doctor_target),
        "--sync-target",
        str(sync_target),
        "--external-dispatch-target",
        str(external_dispatch_target),
        "--grok-accounts-target",
        str(grok_accounts_target),
        "--manager-python",
        str(manager_python),
        command,
    ]
    if command in {"sync", "desired"}:
        assert revision
        argv += [
            "--revision",
            revision,
            "--source-repo",
            str(source_repo),
        ]
        if command == "sync":
            argv += [
                "--canonical-source-root",
                str(canonical_source_root or source_repo),
            ]
        argv += ["--no-fetch"]
    elif command in {"status", "verify"} and desired_bundle:
        argv += ["--desired-bundle-sha256", desired_bundle]
    env = os.environ.copy()
    env["NEXUS_HCOM_AGY_TARGET"] = str(dispatch_target.parent / "hcom-agy-safe")
    env["NEXUS_DSH_AGY_ADAPTER_TARGET"] = str(
        dsh_agy_adapter_target or dispatch_target.parent / "dsh-agy-adapter"
    )
    env["NEXUS_DSH_WORKFLOW_TARGET"] = str(dispatch_target.parent / "nexus-dsh-workflow")
    env["NEXUS_CORE_ISSUE_CHECK_LOCAL_TARGET"] = str(
        dispatch_target.parent / "nexus-core-issue-check-local"
    )
    env["NEXUS_HERMES_CONTROLLER_GUARD_TARGET"] = str(
        dispatch_target.parent / "nexus-hermes-controller-guard"
    )
    env["NEXUS_HERMES_CONTINUATION_CONTROLLER_TARGET"] = str(
        dispatch_target.parent / "nexus-hermes-continuation-controller"
    )
    env["NEXUS_HERMES_CORE_COMPLETION_TARGET"] = str(
        dispatch_target.parent / "nexus-hermes-core-completion"
    )
    env["NEXUS_HERMES_LAUNCHD_TARGET"] = str(dispatch_target.parent / "nexus-hermes-launchd")
    return _run(argv, cwd=ROOT, env=env)


def test_manifest_and_sync_own_dsh_agy_adapter(tmp_path: Path) -> None:
    # DSH retired (Owner authorisation 2026-12-01): the manifest no longer owns the Agy
    # adapter, so sync must not materialize it (historical source stays in runtime_files).
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert "dsh_agy_adapter" not in manifest["components"]
    assert "dsh_workflow_guard" not in manifest["components"]

    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    adapter_target = tmp_path / "dsh-runtime" / "node_modules" / "@nexus" / "dsh-llm-agy-pilot"
    _write_fake_manager(manager_python)

    sync = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
        dsh_agy_adapter_target=adapter_target,
    )
    assert sync.returncode == 0, sync.stderr + sync.stdout
    payload = json.loads(sync.stdout)
    assert "dsh_agy_adapter" not in payload["components"]
    assert "dsh_workflow_guard" not in payload["components"]
    assert not adapter_target.exists() and not adapter_target.is_symlink()
    assert not (dispatch_target.parent / "nexus-dsh-workflow").is_symlink()
    assert not (dispatch_target.parent / "nexus-dsh-workflow").exists()
    # Every other component is still materialized and verified.
    assert payload["components"]
    assert all(c["status"] == "VERIFIED" for c in payload["components"].values()), payload[
        "components"
    ]


def test_sync_unlinks_preexisting_dsh_entrypoints_when_components_absent(tmp_path: Path) -> None:
    # Upgrade path: first sync a generation that still lists both DSH components, then
    # sync one that does not. Links must disappear and not be rebuilt; others unchanged.
    source_repo = _make_source_repo(tmp_path)
    manifest_path = source_repo / "scripts/ops/nexus-host-runtime-manifest.json"
    current_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    legacy_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    legacy_manifest["components"]["dsh_workflow_guard"] = {
        "source_path": "scripts/ops/nexus-dsh-workflow"
    }
    legacy_manifest["components"]["dsh_agy_adapter"] = {
        "source_path": "scripts/ops/dsh-agy-adapter"
    }
    manifest_path.write_text(json.dumps(legacy_manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "legacy generation with DSH components")
    legacy_revision = _git(source_repo, "rev-parse", "HEAD")

    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    adapter_target = tmp_path / "dsh-runtime" / "node_modules" / "@nexus" / "dsh-llm-agy-pilot"
    guard_target = dispatch_target.parent / "nexus-dsh-workflow"
    dependency = tmp_path / "dsh-runtime" / "node_modules" / "@deepseek-ai" / "dsh-llm"
    dependency.mkdir(parents=True)
    (dependency / "package.json").write_text(
        json.dumps({"name": "@deepseek-ai/dsh-llm", "type": "module", "exports": "./index.js"}),
        encoding="utf-8",
    )
    (dependency / "index.js").write_text("export class LlmAdapter {}\n", encoding="utf-8")
    _write_fake_manager(manager_python)

    def _sync(revision: str) -> dict:
        proc = _invoke(
            source_repo,
            runtime_root,
            manager_python,
            dispatch_target,
            sync_target,
            "sync",
            revision=revision,
            dsh_agy_adapter_target=adapter_target,
        )
        assert proc.returncode == 0, proc.stderr + proc.stdout
        return json.loads(proc.stdout)

    legacy = _sync(legacy_revision)
    assert legacy["components"]["dsh_workflow_guard"]["status"] == "VERIFIED"
    assert legacy["components"]["dsh_agy_adapter"]["status"] == "VERIFIED"
    assert guard_target.is_symlink() and adapter_target.is_symlink()
    old_generation = adapter_target.resolve()

    manifest_path.write_text(json.dumps(current_manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "retire DSH components")
    new_revision = _git(source_repo, "rev-parse", "HEAD")

    upgraded = _sync(new_revision)
    assert "dsh_workflow_guard" not in upgraded["components"]
    assert "dsh_agy_adapter" not in upgraded["components"]
    assert not guard_target.is_symlink() and not guard_target.exists()
    assert not adapter_target.is_symlink() and not adapter_target.exists()
    # Other components are unchanged and verified.
    expected = set(legacy["components"]) - {"dsh_workflow_guard", "dsh_agy_adapter"}
    assert set(upgraded["components"]) == expected
    assert all(c["status"] == "VERIFIED" for c in upgraded["components"].values())
    # Known residue: the materialized generation directory is not removed by sync.
    assert old_generation.is_dir()

    again = _sync(new_revision)  # a repeat sync does not rebuild them
    assert not guard_target.exists() and not adapter_target.is_symlink()
    assert "dsh_agy_adapter" not in again["components"]


def test_workflow_doctor_manifest_requires_canonical_source_root(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    manifest_path = source_repo / "scripts/ops/nexus-host-runtime-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["runtime_files"] = [
        entry
        for entry in manifest["runtime_files"]
        if entry["path"] != "nexus/orchestrator/canonical_source_root.py"
    ]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "omit workflow doctor dependency")
    revision = _git(source_repo, "rev-parse", "HEAD")

    manager_python = tmp_path / "manager-python"
    _write_fake_manager(manager_python)
    proc = _invoke(
        source_repo,
        tmp_path / "runtime",
        manager_python,
        tmp_path / "bin" / "nexus-agy-dispatch",
        tmp_path / "bin" / "nexus-host-sync",
        "desired",
        revision=revision,
    )

    assert proc.returncode == 2
    payload = json.loads(proc.stdout)
    assert payload["state"] == "ERROR"
    assert payload["error"] == "HOST_MANIFEST_REQUIRED_RUNTIME_PATH_MISSING"


def test_sync_materializes_exact_generation_and_entrypoints(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python)

    sync = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )

    assert sync.returncode == 0, sync.stderr + sync.stdout
    payload = json.loads(sync.stdout)
    bundle = payload["installed_bundle_sha256"]
    assert payload["state"] == "ALIGNED"
    assert payload["installed_revision"] == revision
    assert payload["desired_bundle_sha256"] == bundle
    assert payload["components"]["agy_dispatch"]["status"] == "VERIFIED"
    assert payload["components"]["agy_quota"]["status"] == "VERIFIED"
    assert payload["components"]["workflow_doctor"]["status"] == "VERIFIED"
    assert "dsh_workflow_guard" not in payload["components"]
    assert payload["components"]["workflow_source_binding"]["status"] == "VERIFIED"
    assert payload["components"]["workflow_source_binding"]["repo_root"] == str(
        source_repo.resolve()
    )
    assert payload["components"]["external_worker_dispatch"]["status"] == "VERIFIED"
    assert payload["components"]["grok_accounts"]["status"] == "VERIFIED"
    assert payload["components"]["agy_account_manager"]["status"] == "VERIFIED"
    assert payload["components"]["hcom_agy_safe"]["status"] == "VERIFIED"
    assert payload["components"]["hermes_controller_guard"]["status"] == "VERIFIED"
    assert payload["components"]["hermes_continuation_controller"]["status"] == "VERIFIED"
    assert payload["components"]["hermes_core_completion"]["status"] == "VERIFIED"
    assert payload["components"]["hermes_launchd"]["status"] == "VERIFIED"
    hcom_target = dispatch_target.parent / "hcom-agy-safe"
    assert hcom_target.is_symlink()
    assert hcom_target.resolve().read_bytes() == HCOM_AGY_SAFE.read_bytes()
    assert not (dispatch_target.parent / "nexus-dsh-workflow").exists()
    hermes_guard_target = dispatch_target.parent / "nexus-hermes-controller-guard"
    hermes_controller_target = dispatch_target.parent / "nexus-hermes-continuation-controller"
    hermes_core_completion_target = dispatch_target.parent / "nexus-hermes-core-completion"
    hermes_launchd_target = dispatch_target.parent / "nexus-hermes-launchd"
    assert hermes_guard_target.is_symlink()
    assert hermes_guard_target.resolve().read_bytes() == HERMES_CONTROLLER_GUARD.read_bytes()
    assert hermes_controller_target.is_symlink()
    assert (
        hermes_controller_target.resolve().read_bytes()
        == HERMES_CONTINUATION_CONTROLLER.read_bytes()
    )
    assert hermes_core_completion_target.is_symlink()
    assert (
        hermes_core_completion_target.resolve().read_bytes() == HERMES_CORE_COMPLETION.read_bytes()
    )
    hermes_launchd_target = dispatch_target.parent / "nexus-hermes-launchd"
    assert hermes_launchd_target.is_symlink()
    assert hermes_launchd_target.resolve().read_bytes() == HERMES_LAUNCHD.read_bytes()
    assert dispatch_target.is_symlink()
    assert (dispatch_target.parent / "nexus-agy-quota").is_symlink()
    assert (dispatch_target.parent / "nexus-workflow-doctor").is_symlink()
    assert (dispatch_target.parent / "nexus-external-worker-dispatch").is_symlink()
    grok_accounts_target = dispatch_target.parent / "nexus-grok-accounts"
    assert grok_accounts_target.is_symlink()
    assert grok_accounts_target.resolve().read_bytes() == GROK_ACCOUNTS.read_bytes()
    assert sync_target.is_symlink()

    snapshot = runtime_root / "releases" / bundle / "snapshot"
    for source, relative in [
        (AGY_REVIEW, "scripts/ops/nexus-agy-review"),
        (AGY_REVIEW_CANARY, "scripts/ops/nexus-agy-review-canary"),
        (AGY_REVIEWER_RUNTIME, "nexus/services/agy_reviewer_runtime.py"),
        (AGY_REVIEWER_PROFILES, "nexus/services/agy_reviewer_profiles.py"),
        (AGY_REVIEWER_CANARY, "nexus/services/agy_reviewer_canary.py"),
        (CANONICAL_SOURCE_ROOT, "nexus/orchestrator/canonical_source_root.py"),
    ]:
        deployed = snapshot / relative
        assert deployed.read_bytes() == source.read_bytes()
    assert (snapshot / "scripts/ops/nexus-agy-review").stat().st_mode & stat.S_IXUSR
    assert (snapshot / "scripts/ops/nexus-agy-review-canary").stat().st_mode & stat.S_IXUSR

    doctor_env = dict(os.environ)
    doctor_env["NEXUS_HOST_RUNTIME_ROOT"] = str(runtime_root)
    doctor_env["NEXUS_WORKFLOW_DOCTOR_SNAPSHOT"] = str(snapshot)
    doctor_help = subprocess.run(
        [str(dispatch_target.parent / "nexus-workflow-doctor"), "--help"],
        cwd=tmp_path,
        env=doctor_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert doctor_help.returncode == 0, doctor_help.stderr + doctor_help.stdout
    assert "--repo-root" in doctor_help.stdout

    receipt = json.loads((runtime_root / "releases" / bundle / "host-generation.json").read_text())
    assert receipt["source_revision"] == revision
    assert receipt["bundle_sha256"] == bundle
    assert receipt["schema"] == "nexus.host_generation.v1"

    observation = json.loads((runtime_root / "last-sync.json").read_text())
    assert observation["state"] == "ALIGNED"
    assert observation["desired_bundle_sha256"] == bundle

    verify = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "verify",
        desired_bundle=bundle,
    )
    assert verify.returncode == 0
    assert json.loads(verify.stdout)["state"] == "ALIGNED"


def test_status_detects_missing_workflow_source_binding(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python)

    sync = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )
    assert sync.returncode == 0
    (runtime_root / "source-binding.json").unlink()

    status = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "status",
    )
    assert status.returncode == 2
    payload = json.loads(status.stdout)
    assert payload["state"] == "DEPENDENCY_DRIFT"
    assert payload["components"]["workflow_source_binding"]["status"] == "MISSING"


def test_sync_rejects_wrong_canonical_source_remote(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    wrong_root = tmp_path / "wrong-root"
    wrong_root.mkdir()
    _git(wrong_root, "init")
    _git(wrong_root, "remote", "add", "origin", "https://github.com/Other/Repo.git")

    manager_python = tmp_path / "manager-python"
    _write_fake_manager(manager_python)
    proc = _invoke(
        source_repo,
        tmp_path / "runtime",
        manager_python,
        tmp_path / "bin" / "nexus-agy-dispatch",
        tmp_path / "bin" / "nexus-host-sync",
        "sync",
        revision=revision,
        canonical_source_root=wrong_root,
    )

    assert proc.returncode == 2
    payload = json.loads(proc.stdout)
    assert payload["state"] == "ERROR"
    assert payload["error"] == "CANONICAL_SOURCE_ROOT_REMOTE_MISMATCH"


def test_second_generation_and_rollback_are_atomic_and_reversible(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    first_revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python)

    one = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=first_revision,
    )
    assert one.returncode == 0
    first_bundle = json.loads(one.stdout)["installed_bundle_sha256"]

    dispatch = source_repo / "scripts" / "ops" / "nexus-agy-dispatch"
    dispatch.write_text(dispatch.read_text() + "\n# generation-two\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-agy-dispatch")
    _git(source_repo, "commit", "-m", "generation two")
    second_revision = _git(source_repo, "rev-parse", "HEAD")

    two = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=second_revision,
    )
    assert two.returncode == 0
    second_bundle = json.loads(two.stdout)["installed_bundle_sha256"]
    assert first_bundle != second_bundle
    assert (runtime_root / "current").resolve().name == second_bundle
    assert (runtime_root / "previous").resolve().name == first_bundle

    rollback = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "rollback",
    )
    assert rollback.returncode == 0, rollback.stderr + rollback.stdout
    assert (runtime_root / "current").resolve().name == first_bundle
    assert (runtime_root / "previous").resolve().name == second_bundle

    verified = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "verify",
        desired_bundle=first_bundle,
    )
    assert verified.returncode == 0
    assert json.loads(verified.stdout)["state"] == "ALIGNED"


def test_manager_dependency_drift_blocks_activation(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python, version="0.1.0")

    proc = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )

    assert proc.returncode == 2
    payload = json.loads(proc.stdout)
    assert payload["state"] == "ERROR"
    assert payload["error"] == "AGY_ACCOUNT_MANAGER_DRIFT"
    assert not (runtime_root / "current").exists()


def test_manager_module_integrity_drift_blocks_activation(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python, module_integrity="DRIFT")

    proc = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )

    assert proc.returncode == 2
    payload = json.loads(proc.stdout)
    assert payload["state"] == "ERROR"
    assert payload["error"] == "AGY_ACCOUNT_MANAGER_DRIFT"
    assert not (runtime_root / "current").exists()


def test_status_detects_stale_desired_bundle(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python)

    synced = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )
    assert synced.returncode == 0

    other = "0" * 64
    status = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "status",
        desired_bundle=other,
    )
    assert status.returncode == 2
    payload = json.loads(status.stdout)
    assert payload["state"] == "STALE"
    assert payload["desired_bundle_sha256"] == other


def test_unrelated_main_movement_does_not_create_new_host_generation(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    first_revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python)

    first = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=first_revision,
    )
    assert first.returncode == 0
    first_payload = json.loads(first.stdout)
    first_bundle = first_payload["installed_bundle_sha256"]

    readme = source_repo / "README.md"
    readme.write_text(readme.read_text() + "main moved\n", encoding="utf-8")
    _git(source_repo, "add", "README.md")
    _git(source_repo, "commit", "-m", "unrelated main movement")
    second_revision = _git(source_repo, "rev-parse", "HEAD")

    second = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=second_revision,
    )
    assert second.returncode == 0
    second_payload = json.loads(second.stdout)
    assert second_payload["state"] == "ALIGNED"
    assert second_payload["installed_bundle_sha256"] == first_bundle
    assert second_payload["desired_bundle_sha256"] == first_bundle
    assert second_payload["installed_revision"] == first_revision
    assert second_payload["source_revision_match"] is False
    assert len(list((runtime_root / "releases").iterdir())) == 1


def test_launchd_installer_writes_periodic_reconcile_job_without_loading(
    tmp_path: Path,
) -> None:
    import plistlib

    home = tmp_path / "home"
    plist = home / "Library" / "LaunchAgents" / "com.nexus.host-sync.plist"
    state_dir = home / ".local" / "state" / "nexus-host-sync"
    env = dict(os.environ)
    env.update({
        "HOME": str(home),
        "NEXUS_HOST_REPO_ROOT": str(ROOT),
        "NEXUS_HOST_SYNC_BIN": str(home / ".local/bin/nexus-host-sync"),
        "NEXUS_HOST_SOURCE_REPO": str(home / ".cache/nexus-host-sync/Nexus-new.git"),
        "NEXUS_HOST_SYNC_PLIST": str(plist),
        "NEXUS_HOST_SYNC_STATE_DIR": str(state_dir),
        "NEXUS_HOST_SYNC_LAUNCHD_LOAD": "0",
    })

    proc = subprocess.run(
        ["bash", str(LAUNCHD_INSTALLER)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    with plist.open("rb") as fh:
        data = plistlib.load(fh)
    assert data["Label"] == "com.nexus.host-sync"
    assert data["RunAtLoad"] is True
    assert data["StartInterval"] == 900
    assert data["ProgramArguments"][1:] == [
        "sync",
        "--track-ref",
        "main",
        "--source-repo",
        str(home / ".cache/nexus-host-sync/Nexus-new.git"),
        "--canonical-source-root",
        str(ROOT),
    ]


def test_manager_venv_symlink_identity_is_preserved(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    real_manager = tmp_path / "manager-real"
    manager_link = tmp_path / "venv" / "bin" / "python"
    manager_link.parent.mkdir(parents=True)
    _write_fake_manager(real_manager)
    manager_link.symlink_to(real_manager)
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"

    proc = _invoke(
        source_repo,
        runtime_root,
        manager_link,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )

    assert proc.returncode == 0, proc.stderr + proc.stdout
    payload = json.loads(proc.stdout)
    observed = payload["components"]["agy_account_manager"]["observed"]
    assert observed["python"] == str(manager_link)
    assert payload["state"] == "ALIGNED"


def test_bootstrap_installer_deploys_exact_host_sync_bytes(tmp_path: Path) -> None:
    target = tmp_path / "bin" / "nexus-host-sync"
    env = dict(os.environ)
    env.update({
        "NEXUS_HOST_REPO_ROOT": str(ROOT),
        "NEXUS_HOST_SYNC_TARGET": str(target),
    })

    proc = subprocess.run(
        ["bash", str(BOOTSTRAP_INSTALLER)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert target.read_bytes() == HOST_SYNC.read_bytes()
    mode = target.stat().st_mode
    assert mode & stat.S_IXUSR
    assert mode & stat.S_IXGRP
    assert mode & stat.S_IXOTH


def test_sync_repairs_incomplete_bootstrap_generation_via_verified_legacy_fallback(
    tmp_path: Path,
) -> None:
    source_repo = _make_source_repo(tmp_path)
    manifest_path = source_repo / "scripts/ops/nexus-host-runtime-manifest.json"
    current_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    legacy_manifest = json.loads(json.dumps(current_manifest))
    legacy_manifest["runtime_files"] = [
        entry
        for entry in legacy_manifest["runtime_files"]
        if entry["path"]
        not in {
            "scripts/ops/nexus-external-worker-dispatch",
            "scripts/ops/install_nexus_external_worker_dispatch.sh",
        }
    ]
    legacy_manifest["components"].pop("external_worker_dispatch", None)
    manifest_path.write_text(json.dumps(legacy_manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "legacy generation")
    legacy_revision = _git(source_repo, "rev-parse", "HEAD")

    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    external_target = tmp_path / "bin" / "nexus-external-worker-dispatch"
    _write_fake_manager(manager_python)

    legacy = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=legacy_revision,
    )
    assert legacy.returncode == 0, legacy.stderr + legacy.stdout
    legacy_payload = json.loads(legacy.stdout)
    legacy_bundle = legacy_payload["installed_bundle_sha256"]
    assert legacy_payload["state"] == "ALIGNED"
    assert "external_worker_dispatch" not in legacy_payload["components"]
    assert not external_target.exists()
    assert not external_target.is_symlink()

    manifest_path.write_text(json.dumps(current_manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "external worker generation")
    new_revision = _git(source_repo, "rev-parse", "HEAD")

    fresh = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=new_revision,
    )
    assert fresh.returncode == 0, fresh.stderr + fresh.stdout
    fresh_payload = json.loads(fresh.stdout)
    new_bundle = fresh_payload["installed_bundle_sha256"]
    assert new_bundle != legacy_bundle

    broken_release = runtime_root / "releases" / new_bundle
    (broken_release / "bin" / "nexus-external-worker-dispatch").unlink()
    generation_path = broken_release / "host-generation.json"
    generation = json.loads(generation_path.read_text(encoding="utf-8"))
    generation.pop("external_dispatcher_sha256", None)
    generation_path.write_text(json.dumps(generation, indent=2, sort_keys=True) + "\n")
    if external_target.is_symlink():
        external_target.unlink()

    repaired = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=new_revision,
    )
    assert repaired.returncode == 0, repaired.stderr + repaired.stdout
    repaired_payload = json.loads(repaired.stdout)
    assert repaired_payload["state"] == "ALIGNED"
    assert repaired_payload["installed_bundle_sha256"] == new_bundle
    assert repaired_payload["components"]["external_worker_dispatch"]["status"] == "VERIFIED"
    assert external_target.is_symlink()
    assert (runtime_root / "current").resolve().name == new_bundle
    assert (runtime_root / "previous").resolve().name == legacy_bundle
    assert not any(
        child.name.startswith(".invalid-") for child in (runtime_root / "releases").iterdir()
    )

    rollback = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "rollback",
    )
    assert rollback.returncode == 0, rollback.stderr + rollback.stdout
    rollback_payload = json.loads(rollback.stdout)
    assert rollback_payload["state"] == "INSTALLED"
    assert rollback_payload["installed_bundle_sha256"] == legacy_bundle
    assert "external_worker_dispatch" not in rollback_payload["components"]
    assert not external_target.exists()
    assert not external_target.is_symlink()


def test_manifest_missing_canonical_source_root_fails_closed(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    manifest_path = source_repo / "scripts/ops/nexus-host-runtime-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["runtime_files"] = [
        entry
        for entry in manifest["runtime_files"]
        if entry.get("path") != "nexus/orchestrator/canonical_source_root.py"
    ]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "remove canonical_source_root from manifest")
    revision = _git(source_repo, "rev-parse", "HEAD")

    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python)

    proc = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )

    assert proc.returncode == 2
    payload = json.loads(proc.stdout)
    assert payload["state"] == "ERROR"
    assert payload["error"] == "HOST_MANIFEST_REQUIRED_RUNTIME_PATH_MISSING"
    assert not (runtime_root / "current").exists()


def test_hermes_runtime_components_rollback_to_generation_without_entrypoints(
    tmp_path: Path,
) -> None:
    source_repo = _make_source_repo(tmp_path)
    manifest_path = source_repo / "scripts/ops/nexus-host-runtime-manifest.json"
    current_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    legacy_manifest = json.loads(json.dumps(current_manifest))
    legacy_manifest["runtime_files"] = [
        entry
        for entry in legacy_manifest["runtime_files"]
        if entry["path"]
        not in {
            "scripts/ops/nexus-hermes-controller-guard",
            "scripts/ops/nexus-hermes-continuation-controller",
        }
    ]
    legacy_manifest["components"].pop("hermes_controller_guard", None)
    legacy_manifest["components"].pop("hermes_continuation_controller", None)
    manifest_path.write_text(json.dumps(legacy_manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "legacy generation without Hermes runtime")
    legacy_revision = _git(source_repo, "rev-parse", "HEAD")

    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    hermes_guard_target = dispatch_target.parent / "nexus-hermes-controller-guard"
    hermes_controller_target = dispatch_target.parent / "nexus-hermes-continuation-controller"
    _write_fake_manager(manager_python)

    legacy = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=legacy_revision,
    )
    assert legacy.returncode == 0, legacy.stderr + legacy.stdout
    assert not hermes_guard_target.exists()
    assert not hermes_guard_target.is_symlink()
    assert not hermes_controller_target.exists()
    assert not hermes_controller_target.is_symlink()

    manifest_path.write_text(json.dumps(current_manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "Hermes runtime generation")
    hermes_revision = _git(source_repo, "rev-parse", "HEAD")

    upgraded = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=hermes_revision,
    )
    assert upgraded.returncode == 0, upgraded.stderr + upgraded.stdout
    upgraded_payload = json.loads(upgraded.stdout)
    assert upgraded_payload["components"]["hermes_controller_guard"]["status"] == "VERIFIED"
    assert upgraded_payload["components"]["hermes_continuation_controller"]["status"] == "VERIFIED"
    assert hermes_guard_target.is_symlink()
    assert hermes_controller_target.is_symlink()

    rollback = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "rollback",
    )
    assert rollback.returncode == 0, rollback.stderr + rollback.stdout
    rollback_payload = json.loads(rollback.stdout)
    assert "hermes_controller_guard" not in rollback_payload["components"]
    assert "hermes_continuation_controller" not in rollback_payload["components"]
    assert not hermes_guard_target.exists()
    assert not hermes_guard_target.is_symlink()
    assert not hermes_controller_target.exists()
    assert not hermes_controller_target.is_symlink()


def test_sync_materializes_core_issue_check_local_entrypoint(tmp_path: Path) -> None:
    source_repo = _make_source_repo(tmp_path)
    revision = _git(source_repo, "rev-parse", "HEAD")
    runtime_root = tmp_path / "runtime"
    manager_python = tmp_path / "manager-python"
    dispatch_target = tmp_path / "bin" / "nexus-agy-dispatch"
    sync_target = tmp_path / "bin" / "nexus-host-sync"
    _write_fake_manager(manager_python)

    sync = _invoke(
        source_repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )

    assert sync.returncode == 0, sync.stderr + sync.stdout
    payload = json.loads(sync.stdout)
    assert payload["components"].get("core_issue_check_local", {}).get("status") == "VERIFIED"

    target = dispatch_target.parent / "nexus-core-issue-check-local"
    assert target.is_symlink()
    assert target.resolve().read_bytes() == CORE_ISSUE_CHECK_LOCAL.read_bytes()


_CORE_ISSUE_TUPLE = (
    '        (\n            "core_issue_check_local",\n'
    '            "scripts/ops/nexus-core-issue-check-local",\n'
    "            _core_issue_check_local_target(),\n        ),\n"
)


def _make_old_then_new_repo(tmp_path: Path) -> tuple[Path, str, str]:
    """Commit A: host-sync/manifest unaware of core_issue_check_local; B: current tree."""
    repo = _make_source_repo(tmp_path)
    new_script = (repo / "scripts/ops/nexus-host-sync").read_text(encoding="utf-8")
    new_manifest = json.loads(
        (repo / "scripts/ops/nexus-host-runtime-manifest.json").read_text(encoding="utf-8")
    )
    old_script = new_script.replace(_CORE_ISSUE_TUPLE, "")
    assert (
        old_script.count('core_issue_check_local",')
        == new_script.count('core_issue_check_local",') - 2
    )
    old_manifest = json.loads(json.dumps(new_manifest))
    del old_manifest["components"]["core_issue_check_local"]
    (repo / "scripts/ops/nexus-host-sync").write_text(old_script, encoding="utf-8")
    (repo / "scripts/ops/nexus-host-runtime-manifest.json").write_text(
        json.dumps(old_manifest, indent=2) + "\n", encoding="utf-8"
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "generation A (old host-sync)")
    rev_a = _git(repo, "rev-parse", "HEAD")
    (repo / "scripts/ops/nexus-host-sync").write_text(new_script, encoding="utf-8")
    (repo / "scripts/ops/nexus-host-runtime-manifest.json").write_text(
        json.dumps(new_manifest, indent=2) + "\n", encoding="utf-8"
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "generation B (new host-sync + component)")
    return repo, rev_a, _git(repo, "rev-parse", "HEAD")


def _invoke_with_script(
    script: Path,
    *args: object,
    extra_env: dict[str, str] | None = None,
    **kwargs: object,
) -> subprocess.CompletedProcess[str]:
    """Run `_invoke` against a different host-sync script and optional extra env."""
    module = sys.modules[__name__]
    original_script = module.HOST_SYNC
    saved = {k: os.environ.get(k) for k in (extra_env or {})}
    module.HOST_SYNC = script
    os.environ.update(extra_env or {})
    try:
        return module._invoke(*args, **kwargs)  # type: ignore[arg-type]
    finally:
        module.HOST_SYNC = original_script
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _write_old_script(repo: Path, revision: str, dest: Path) -> Path:
    proc = _run(["git", "-C", str(repo), "show", f"{revision}:scripts/ops/nexus-host-sync"])
    assert proc.returncode == 0, proc.stderr
    dest.write_text(proc.stdout, encoding="utf-8")
    return dest


def _reexec_env(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    manager_python = tmp_path / "manager-python"
    _write_fake_manager(manager_python)
    return (
        tmp_path / "runtime",
        manager_python,
        tmp_path / "bin" / "nexus-agy-dispatch",
        tmp_path / "bin" / "nexus-host-sync",
    )


def test_sync_reexecs_new_host_sync_to_activate_new_component_in_one_call(
    tmp_path: Path,
) -> None:
    repo, rev_a, rev_b = _make_old_then_new_repo(tmp_path)
    runtime_root, manager_python, dispatch_target, sync_target = _reexec_env(tmp_path)
    old_script = _write_old_script(repo, rev_a, tmp_path / "old-host-sync")

    first = _invoke_with_script(
        old_script,
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=rev_a,
    )
    assert first.returncode == 0, first.stdout + first.stderr
    assert "reexec" not in json.loads(first.stdout)
    entrypoint = dispatch_target.parent / "nexus-core-issue-check-local"
    assert not entrypoint.exists()

    second = _invoke_with_script(
        old_script,
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=rev_b,
    )
    assert second.returncode == 0, second.stdout + second.stderr
    payload = json.loads(second.stdout)
    assert payload["state"] == "ALIGNED"
    assert payload["reexec"]["exit_code"] == 0
    assert payload["reexec"]["from_sha256"] != payload["reexec"]["to_sha256"]
    assert entrypoint.is_symlink()
    assert payload["components"]["core_issue_check_local"]["status"] == "VERIFIED"


def test_sync_reexecs_when_launched_through_installed_symlink(tmp_path: Path) -> None:
    """#2758: launchd runs the installed `sync_target` symlink. `_activate` repoints
    it to the new script, so a from-hash taken after activation equals the to-hash
    and the re-exec never fires. The running script's hash must be captured first."""
    repo, rev_a, rev_b = _make_old_then_new_repo(tmp_path)
    runtime_root, manager_python, dispatch_target, sync_target = _reexec_env(tmp_path)
    old_script = _write_old_script(repo, rev_a, tmp_path / "old-host-sync")
    first = _invoke_with_script(
        old_script,
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=rev_a,
    )
    assert first.returncode == 0, first.stdout + first.stderr
    assert sync_target.is_symlink()
    old_bytes = sync_target.resolve().read_bytes()
    assert old_bytes == old_script.read_bytes()

    second = _invoke_with_script(
        sync_target,
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=rev_b,
    )
    assert second.returncode == 0, second.stdout + second.stderr
    payload = json.loads(second.stdout)
    assert sync_target.resolve().read_bytes() != old_bytes
    assert "reexec" in payload, payload
    assert payload["reexec"]["from_sha256"] == hashlib.sha256(old_bytes).hexdigest()
    assert (
        payload["reexec"]["to_sha256"]
        == hashlib.sha256(sync_target.resolve().read_bytes()).hexdigest()
    )
    assert payload["reexec"]["from_sha256"] != payload["reexec"]["to_sha256"]
    assert payload["reexec"]["exit_code"] == 0
    assert payload["state"] == "ALIGNED"
    entrypoint = dispatch_target.parent / "nexus-core-issue-check-local"
    assert entrypoint.is_symlink()
    assert payload["components"]["core_issue_check_local"]["status"] == "VERIFIED"


def test_sync_does_not_reexec_when_host_sync_bytes_equal(tmp_path: Path) -> None:
    repo = _make_source_repo(tmp_path)
    revision = _git(repo, "rev-parse", "HEAD")
    runtime_root, manager_python, dispatch_target, sync_target = _reexec_env(tmp_path)
    result = _invoke(
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=revision,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "reexec" not in json.loads(result.stdout)


def test_sync_reexec_guard_env_prevents_reexec(tmp_path: Path) -> None:
    repo, rev_a, rev_b = _make_old_then_new_repo(tmp_path)
    runtime_root, manager_python, dispatch_target, sync_target = _reexec_env(tmp_path)
    old_script = _write_old_script(repo, rev_a, tmp_path / "old-host-sync")
    guard = {"NEXUS_HOST_SYNC_REEXEC": "1"}
    first = _invoke_with_script(
        old_script,
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=rev_a,
        extra_env=guard,
    )
    assert first.returncode == 0, first.stdout + first.stderr
    second = _invoke_with_script(
        old_script,
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=rev_b,
        extra_env=guard,
    )
    payload = json.loads(second.stdout)
    assert "reexec" not in payload
    assert (runtime_root / "current").is_symlink()
    assert not (dispatch_target.parent / "nexus-core-issue-check-local").exists()


def test_sync_reexec_failure_is_fail_closed_and_keeps_switched_release(
    tmp_path: Path,
) -> None:
    repo, _rev_a, rev_b = _make_old_then_new_repo(tmp_path)
    # Make commit B's host-sync crash on any invocation after activation.
    script = repo / "scripts/ops/nexus-host-sync"
    script.write_text(
        script
        .read_text(encoding="utf-8")
        .replace(
            "def main(argv",
            'def _boom() -> None:\n    raise SystemExit("child exploded")\n\n\ndef main(argv',
            1,
        )
        .replace(
            "    args = parser.parse_args(argv)\n",
            '    args = parser.parse_args(argv)\n    if os.environ.get("NEXUS_HOST_SYNC_REEXEC") == "1":\n        _boom()\n',
            1,
        ),
        encoding="utf-8",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "generation C (crashing child)")
    rev_c = _git(repo, "rev-parse", "HEAD")
    runtime_root, manager_python, dispatch_target, sync_target = _reexec_env(tmp_path)
    result = _invoke(
        repo,
        runtime_root,
        manager_python,
        dispatch_target,
        sync_target,
        "sync",
        revision=rev_c,
    )
    assert result.returncode != 0
    payload = json.loads(result.stdout)
    assert payload["state"] == "ERROR"
    assert payload["error"] == "HOST_SYNC_REEXEC_FAILED"
    assert "child exploded" in payload["detail"]
    assert payload["reexec"]["exit_code"] != 0
    # The new generation stays switched (no automatic rollback).
    current = json.loads((runtime_root / "current" / "host-generation.json").read_text())
    assert current["source_revision"] == rev_c


# --- #2379: host snapshot must carry the Agy write-boundary import closure ---

# Packages the host snapshot deliberately ships as PEP 420 namespace packages
# (their __init__.py pulls in heavy modules and is intentionally not installed).
_SNAPSHOT_NAMESPACE_PACKAGES = frozenset({"nexus", "nexus.services", "nexus.orchestrator"})


def _manifest_runtime_paths() -> set[str]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {entry["path"] for entry in manifest["runtime_files"]}


def _module_file(name: str) -> str | None:
    base = Path(*name.split("."))
    if (ROOT / base / "__init__.py").is_file():
        return (base / "__init__.py").as_posix()
    if (ROOT / base).with_suffix(".py").is_file():
        return base.with_suffix(".py").as_posix()
    return None


def _nexus_imports(tree: ast.AST) -> set[str]:
    """nexus.* modules imported by ``tree``, including function-level imports and
    ``import_module("nexus....")`` literals. Imports inside a ``try`` whose handler
    catches ``Exception`` (best-effort, failure swallowed) are optional and skipped."""
    found: set[str] = set()

    def visit(node: ast.AST, optional: bool) -> None:
        if isinstance(node, ast.Try):
            swallows = any(
                isinstance(h.type, ast.Name) and h.type.id in {"Exception", "BaseException"}
                for h in node.handlers
            )
            for child in node.body:
                visit(child, optional or swallows)
            for child in [*node.handlers, *node.orelse, *node.finalbody]:
                visit(child, optional)
            return
        if not optional:
            if isinstance(node, ast.Import):
                found.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                found.add(node.module)
                found.update(f"{node.module}.{a.name}" for a in node.names)
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, (ast.Name, ast.Attribute))
                and getattr(node.func, "id", getattr(node.func, "attr", "")) == "import_module"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                found.add(node.args[0].value)
        for child in ast.iter_child_nodes(node):
            visit(child, optional)

    visit(tree, False)
    return {m for m in found if m == "nexus" or m.startswith("nexus.")}


def _static_nexus_closure(entry: Path) -> set[str]:
    files: set[str] = set()
    pending = [entry]
    while pending:
        tree = ast.parse(pending.pop().read_text(encoding="utf-8"))
        for module in _nexus_imports(tree):
            parts = module.split(".")
            for i in range(1, len(parts) + 1):
                name = ".".join(parts[:i])
                if name in _SNAPSHOT_NAMESPACE_PACKAGES:
                    continue
                rel = _module_file(name)
                if rel is not None and rel not in files:
                    files.add(rel)
                    pending.append(ROOT / rel)
    return files


def test_manifest_covers_agy_dispatch_nexus_import_closure() -> None:
    closure = _static_nexus_closure(DISPATCH)
    assert set(_EXECUTORS_RUNTIME_PATHS) <= closure
    missing = sorted(closure - _manifest_runtime_paths())
    assert missing == []


def test_pre_executors_manifest_still_parses_for_rollback(tmp_path: Path) -> None:
    # Rollback validates the previous generation's manifest, which predates the
    # executors entries, so they must not be in the parser's required set; the
    # import-closure test above is what keeps them in the current manifest.
    source_repo = _make_source_repo(tmp_path)
    manifest_path = source_repo / "scripts/ops/nexus-host-runtime-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["runtime_files"] = [
        entry
        for entry in manifest["runtime_files"]
        if entry["path"] not in _EXECUTORS_RUNTIME_PATHS
    ]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _git(source_repo, "add", "scripts/ops/nexus-host-runtime-manifest.json")
    _git(source_repo, "commit", "-m", "pre-executors manifest")
    revision = _git(source_repo, "rev-parse", "HEAD")
    manager_python = tmp_path / "manager-python"
    _write_fake_manager(manager_python)
    proc = _invoke(
        source_repo,
        tmp_path / "runtime",
        manager_python,
        tmp_path / "bin" / "nexus-agy-dispatch",
        tmp_path / "bin" / "nexus-host-sync",
        "desired",
        revision=revision,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_manifest_only_snapshot_imports_agy_dispatch_boundary(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot"
    for rel in _manifest_runtime_paths():
        if not rel.endswith(".py") or not rel.startswith("nexus/"):
            continue
        target = snapshot / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)
    code = (
        "import sys; sys.path.insert(0, sys.argv[1])\n"
        "import nexus.executors.agy_dispatch_boundary as b\n"
        "assert b.__file__.startswith(sys.argv[1]), b.__file__\n"
        "assert callable(b.boundary_available)\n"
    )
    proc = _run([sys.executable, "-I", "-S", "-c", code, str(snapshot)])
    assert proc.returncode == 0, proc.stderr


def test_manifest_covers_external_worker_dispatch_nexus_import_closure() -> None:
    # The host-installed external dispatcher imports provider pools lazily
    # (e.g. nexus.services.claude_account_pool, #2127); a lazy import missing
    # from the snapshot fails only when that provider is first used.
    closure = _static_nexus_closure(ROOT / "scripts/ops/nexus-external-worker-dispatch")
    assert "nexus/services/claude_account_pool.py" in closure
    missing = sorted(closure - _manifest_runtime_paths())
    assert missing == []
