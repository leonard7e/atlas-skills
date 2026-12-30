"""Write, execution, and closure commands for Slice 5c: check, run-checks, accept, issue/proposal close."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from atlas_cli.commands_read import (
    bounded_tail_from_file,
    compile_regex,
    resolve_entity_scope,
)
from atlas_cli.digests import (
    CheckEval,
    DigestEngine,
    derive_requirement_coverage,
    discover_changed_paths,
    evaluate_check,
)
from atlas_cli.model import (
    CHECK_ID_RE,
    REQ_ID_RE,
    Workspace,
    load_workspace,
    normalize_path_prefix,
    normalize_relpath,
    path_matches_prefix,
    update_frontmatter_fields,
)


def _load_checks_raw(root: Path) -> tuple[Path, dict[str, Any]]:
    path = root / ".agents" / "atlas" / "checks.json"
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        data = {"schema_version": 1, "checks": []}
    if "checks" not in data or not isinstance(data["checks"], list):
        data["checks"] = []
    return path, data


def _save_checks_raw(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _block_on_duplicates(ws: Workspace) -> bool:
    if ws.duplicate_ids:
        dups = ", ".join(sorted(ws.duplicate_ids))
        print(
            f"Error: duplicate IDs detected ({dups}). Resolve with 'atlas next-id' and 'atlas repair-id' first.",
            file=sys.stderr,
        )
        return True
    return False


def _validate_check_links(ws: Workspace, reqs: list[str], enforces: list[str], runbook: str | None) -> list[str]:
    errs: list[str] = []
    all_reqs = ws.all_requirements()
    if not reqs and not enforces:
        errs.append("check must link at least one requirement (--reqs) or module (--enforces)")
    for r in reqs:
        if not REQ_ID_RE.match(r) or r not in all_reqs:
            errs.append(f"unknown requirement '{r}'")
    for m in enforces:
        if m not in ws.modules:
            errs.append(f"unknown module '{m}'")
    if runbook and runbook not in ws.knowledge:
        errs.append(f"unknown runbook Knowledge topic '{runbook}'")
    return errs


def cmd_check_add(
    root: Path,
    *,
    check_id: str,
    mode: str,
    tier: str,
    reqs: list[str],
    enforces: list[str],
    argv: list[str],
    check_files: list[str],
    requires: list[str],
    prompt: str | None,
    runbook: str | None,
) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    if _block_on_duplicates(ws):
        return 1
    if not CHECK_ID_RE.match(check_id):
        print(
            f"Error: invalid check ID '{check_id}' (must match chk-<kebab-slug>). "
            "Hint: run 'atlas guide checks'.",
            file=sys.stderr,
        )
        return 1
    if check_id in ws.checks:
        print(f"Error: check '{check_id}' already exists. Use 'atlas check set'.", file=sys.stderr)
        return 1

    errs = _validate_check_links(ws, reqs, enforces, runbook)
    if mode == "automated":
        if not argv:
            errs.append("automated check requires --argv")
        if not check_files:
            errs.append("automated check requires --check-files")
    elif mode == "manual":
        if not prompt:
            errs.append("manual check requires --prompt")
        if argv or check_files:
            errs.append("manual check must not specify --argv or --check-files")
    if errs:
        for e in errs:
            print(f"Error: {e}", file=sys.stderr)
        print("Hint: run 'atlas guide checks'.", file=sys.stderr)
        return 1

    entry: dict[str, Any] = {
        "id": check_id,
        "mode": mode,
        "tier": tier,
    }
    if mode == "automated":
        entry["argv"] = list(argv)
        if requires:
            entry["requires"] = list(requires)
        entry["check_files"] = [normalize_relpath(p) for p in check_files]
    else:
        entry["prompt"] = prompt
    if enforces:
        entry["enforces"] = list(enforces)
    entry["reqs"] = list(reqs)
    if runbook:
        entry["runbook"] = runbook
    entry["accepted"] = False
    entry["spec_digests"] = {}

    path, data = _load_checks_raw(root)
    data["checks"].append(entry)
    _save_checks_raw(path, data)
    print(f"Added candidate check '{check_id}' ({mode}/{tier}, accepted=false).")
    return 0


def cmd_check_set(
    root: Path,
    *,
    check_id: str,
    tier: str | None = None,
    reqs: list[str] | None = None,
    enforces: list[str] | None = None,
    argv: list[str] | None = None,
    check_files: list[str] | None = None,
    requires: list[str] | None = None,
    prompt: str | None = None,
    runbook: str | None = None,
) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    if _block_on_duplicates(ws):
        return 1
    path, data = _load_checks_raw(root)
    target = next((c for c in data["checks"] if c.get("id") == check_id), None)
    if target is None:
        print(f"Error: check '{check_id}' not found.", file=sys.stderr)
        return 1

    mode = target.get("mode", "automated")
    new_reqs = list(reqs) if reqs is not None else list(target.get("reqs", []))
    new_enforces = list(enforces) if enforces is not None else list(target.get("enforces", []))
    new_runbook = runbook if runbook is not None else target.get("runbook")
    errs = _validate_check_links(ws, new_reqs, new_enforces, new_runbook)
    if mode == "manual" and (argv is not None or check_files is not None):
        errs.append("manual check cannot set --argv or --check-files")
    if mode == "automated" and prompt is not None:
        errs.append("automated check cannot set --prompt")
    if errs:
        for e in errs:
            print(f"Error: {e}", file=sys.stderr)
        return 1

    if tier is not None:
        target["tier"] = tier
    if reqs is not None:
        target["reqs"] = new_reqs
    if enforces is not None:
        if new_enforces:
            target["enforces"] = new_enforces
        else:
            target.pop("enforces", None)
    if argv is not None:
        target["argv"] = list(argv)
    if check_files is not None:
        target["check_files"] = [normalize_relpath(p) for p in check_files]
    if requires is not None:
        if requires:
            target["requires"] = list(requires)
        else:
            target.pop("requires", None)
    if prompt is not None:
        target["prompt"] = prompt
    if runbook is not None:
        if runbook:
            target["runbook"] = runbook
        else:
            target.pop("runbook", None)

    _save_checks_raw(path, data)
    note = " (binding is now binding-stale until 'atlas accept')" if target.get("accepted") else ""
    print(f"Updated check '{check_id}'{note}.")
    return 0


def cmd_check_remove(root: Path, check_id: str) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    if _block_on_duplicates(ws):
        return 1
    path, data = _load_checks_raw(root)
    before = len(data["checks"])
    data["checks"] = [c for c in data["checks"] if c.get("id") != check_id]
    if len(data["checks"]) == before:
        print(f"Error: check '{check_id}' not found.", file=sys.stderr)
        return 1
    _save_checks_raw(path, data)
    print(f"Removed check '{check_id}' from checks.json.")
    return 0


def cmd_check_global_inputs(root: Path, set_paths: list[str] | None, clear: bool) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    path, data = _load_checks_raw(root)
    if not clear and set_paths is None:
        cur = data.get("global_inputs", [])
        if cur:
            print("Global inputs: " + ", ".join(cur))
        else:
            print("Global inputs: none")
        return 0
    if _block_on_duplicates(ws):
        return 1
    if clear:
        data.pop("global_inputs", None)
        _save_checks_raw(path, data)
        print("Cleared global_inputs.")
        return 0
    cleaned = sorted({normalize_path_prefix(p) for p in (set_paths or []) if p.strip()})
    if cleaned:
        data["global_inputs"] = cleaned
    else:
        data.pop("global_inputs", None)
    _save_checks_raw(path, data)
    print("Updated global_inputs: " + (", ".join(cleaned) if cleaned else "none"))
    return 0


def _current_vcs_rev(root: Path) -> str | None:
    res = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=root,
        text=True,
        capture_output=True,
    )
    return res.stdout.strip() if res.returncode == 0 and res.stdout.strip() else None


def _check_executable_available(cmd: str, root: Path) -> bool:
    if "/" in cmd:
        p = Path(cmd)
        if not p.is_absolute():
            p = root / p
        return p.is_file()
    return shutil.which(cmd) is not None


def _select_affected_checks(
    ws: Workspace,
    engine: DigestEngine,
    evals: dict[str, CheckEval],
    changed: list[str],
    tier: str,
) -> list[str]:
    changed_set = set(changed)
    global_hit = any(
        any(path_matches_prefix(p, gp) for gp in ws.global_inputs)
        for p in changed
    )
    selected: list[str] = []
    for cid, ev in sorted(evals.items()):
        chk = ev.check
        if not chk.accepted:
            continue
        if tier == "work" and chk.tier != "work":
            continue
        # Already code-stale, binding-stale, or failing in chosen tier
        is_failing = (
            (chk.mode == "automated" and ev.receipt and ev.receipt.get("status") == "fail")
            or ev.manual_state == "manual-fail"
        )
        if ev.binding_stale or ev.code_stale or is_failing or ev.manual_state == "manual-stale":
            selected.append(cid)
            continue
        if chk.mode == "automated":
            inputs = set(engine.automated_code_files(chk)) | set(chk.check_files)
            if (inputs & changed_set) or global_hit:
                selected.append(cid)
        else:
            # Manual check affected only by direct module files (not transitive or global_inputs)
            direct_files: set[str] = set()
            for mid in engine.direct_module_ids_for_check(chk):
                direct_files.update(engine.module_owned_files(mid))
            if direct_files & changed_set:
                selected.append(cid)
    return selected


def cmd_run_checks(
    root: Path,
    *,
    tier: str = "work",
    explicit_checks: list[str] | None = None,
    affected: bool = False,
    scope_ids: list[str] | None = None,
    match_pattern: str | None = None,
    base_rev: str | None = None,
    force: bool = False,
) -> int:
    match_re, rx_err = compile_regex(match_pattern, "--match")
    if rx_err:
        print(f"Error: {rx_err}", file=sys.stderr)
        return 1

    ws = load_workspace(root, load_archive_bodies=False)
    scoped_checks: set[str] | None = None
    if scope_ids:
        scoped, scope_errs = resolve_entity_scope(ws, scope_ids)
        if scope_errs:
            print("Error: " + "; ".join(scope_errs), file=sys.stderr)
            return 1
        scoped_checks = scoped["checks"]

    engine = DigestEngine(ws)
    evals = {cid: evaluate_check(engine, chk) for cid, chk in sorted(ws.checks.items())}

    if explicit_checks:
        missing = [c for c in explicit_checks if c not in ws.checks]
        if missing:
            print(f"Error: unknown check ID(s): {', '.join(missing)}", file=sys.stderr)
            return 1
        selected_ids = list(dict.fromkeys(explicit_checks))
    elif affected:
        changed = discover_changed_paths(root, base_rev=base_rev)
        if changed is None:
            print(
                "Error: '--affected' requires a Git repository. Pass '--check <id...>' or omit '--affected'.",
                file=sys.stderr,
            )
            return 1
        selected_ids = _select_affected_checks(ws, engine, evals, changed, tier)
    else:
        selected_ids = [
            cid
            for cid, ev in sorted(evals.items())
            if ev.check.accepted and (tier == "all" or ev.check.tier == "work")
        ]

    # Narrow non-explicit selection with --scope and --match (accepted-only invariant preserved).
    if not explicit_checks:
        if scoped_checks is not None:
            selected_ids = [cid for cid in selected_ids if cid in scoped_checks]
        if match_re is not None:
            selected_ids = [cid for cid in selected_ids if match_re.search(cid)]

    if not selected_ids:
        print("No matching checks to run.")
        return 0

    receipts_dir = ws.atlas_dir / ".cache" / "receipts"
    logs_dir = ws.atlas_dir / ".cache" / "logs"
    receipts_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    vcs_rev = _current_vcs_rev(root)

    pass_count = 0
    failures: list[tuple[str, CheckEval, Path | None]] = []
    blocked_list: list[tuple[str, CheckEval, str]] = []
    binding_stale_notes: list[str] = []
    manual_lines: list[str] = []
    arch_lines: list[str] = []
    touched_reqs: set[str] = set()

    for cid in selected_ids:
        ev = evals[cid]
        chk = ev.check
        touched_reqs.update(chk.reqs)

        if chk.mode == "manual":
            mstate = ev.manual_state or "manual-pending"
            if ev.binding_stale:
                label = f"⚠ binding-stale ({mstate})"
                binding_stale_notes.append(f"{cid}: {label}")
            else:
                label = mstate
            manual_lines.append(f"{cid}: {label}")
            if mstate == "manual-fail":
                failures.append((cid, ev, None))
            continue

        # Automated check
        assert ev.composite_digest is not None
        digest_hex = ev.composite_digest.removeprefix("sha256:")
        rpath = receipts_dir / f"{cid}-{digest_hex}.json"
        lpath = logs_dir / f"{cid}-{digest_hex}.log"
        log_rel = ws.relpath(lpath)

        # Check prerequisites & argv[0] availability (always recheck even if blocked receipt exists)
        missing_tools = [t for t in chk.requires if not _check_executable_available(t, root)]
        if chk.argv and not _check_executable_available(chk.argv[0], root):
            if chk.argv[0] not in missing_tools:
                missing_tools.insert(0, chk.argv[0])

        if missing_tools:
            reason = f"missing {', '.join(missing_tools)} on PATH"
            rec = {
                "check_id": cid,
                "composite_digest": ev.composite_digest,
                "status": "blocked",
                "exit_code": None,
                "log_path": None,
                "argv": chk.argv,
                "reason": reason,
            }
            if vcs_rev:
                rec["vcs_rev"] = vcs_rev
            rpath.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
            ev.receipt = rec
            blocked_list.append((cid, ev, reason))
            if chk.enforces:
                arch_lines.append(f"{cid} (enforces: {', '.join(chk.enforces)} — blocked: {reason})")
            continue

        # Reuse cached pass if not forced (do not read full log file into memory).
        cached = ev.receipt
        if not force and cached and cached.get("status") == "pass":
            status = "pass"
        else:
            with lpath.open("wb") as log_file:
                proc = subprocess.run(
                    chk.argv,
                    cwd=root,
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                )
            exit_code = proc.returncode
            status = "pass" if exit_code == 0 else "fail"
            rec = {
                "check_id": cid,
                "composite_digest": ev.composite_digest,
                "status": status,
                "exit_code": exit_code,
                "log_path": log_rel,
                "argv": chk.argv,
            }
            if vcs_rev:
                rec["vcs_rev"] = vcs_rev
            rpath.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
            ev.receipt = rec

        if status == "pass":
            pass_count += 1
            if ev.binding_stale:
                binding_stale_notes.append(f"{cid}: ⚠ binding-stale (pass)")
            if chk.enforces:
                arch_lines.append(f"{cid} (enforces: {', '.join(chk.enforces)} — {'binding-stale (pass)' if ev.binding_stale else 'pass'})")
        else:
            if ev.binding_stale:
                binding_stale_notes.append(f"{cid}: ⚠ binding-stale (fail)")
            failures.append((cid, ev, lpath))
            if chk.enforces:
                arch_lines.append(f"{cid} (enforces: {', '.join(chk.enforces)} — {'binding-stale (fail)' if ev.binding_stale else 'fail'})")

    # Re-evaluate coverage after executing checks
    post_evals = {cid: evaluate_check(engine, chk) for cid, chk in sorted(ws.checks.items())}

    # Print reasoning-safe summary
    print(f"Checks summary: pass: {pass_count}, fail: {len(failures)}, blocked: {len(blocked_list)}")
    for line in binding_stale_notes:
        print(f"  {line}")
    for line in arch_lines:
        print(f"  {line}")
    for line in manual_lines:
        print(f"  {line}")
    for cid, ev, reason in blocked_list:
        prefix = "binding-stale" if ev.binding_stale else ("code-stale" if ev.code_stale else "")
        tag = f"{prefix} (blocked: {reason})" if prefix else f"blocked ({reason})"
        print(f"  ⚠ {cid}: {tag}")

    printed_tail = False
    for cid, ev, lpath in failures:
        state_lbl = "⚠ binding-stale (fail)" if ev.binding_stale else ("manual-fail" if ev.check.mode == "manual" else "fail")
        if lpath is not None and lpath.is_file():
            tail, total_lines = bounded_tail_from_file(lpath)
            print(f"  ✗ {cid}: {state_lbl} ({total_lines} lines, log: {ws.relpath(lpath)})")
            if not printed_tail and tail:
                print("--- failure log tail (last <=40 lines / <=4 KiB) ---")
                print(tail)
                print(f"--- end log tail (inspect selectively: atlas log {cid} --match <regex>) ---")
                printed_tail = True
        else:
            print(f"  ✗ {cid}: {state_lbl}")

    if touched_reqs:
        cov_parts = [f"{r}={derive_requirement_coverage(r, post_evals)}" for r in sorted(touched_reqs)]
        print("Coverage: " + ", ".join(cov_parts))

    if failures:
        return 1
    if blocked_list:
        return 2
    return 0


def cmd_accept(
    root: Path,
    *,
    check_ids: list[str],
    manual_status: str | None = None,
    note: str | None = None,
) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    if _block_on_duplicates(ws):
        return 1
    if manual_status == "skipped" and not (note and note.strip()):
        print("Error: '--manual skipped' requires a non-empty '--note'.", file=sys.stderr)
        return 1

    engine = DigestEngine(ws)
    path, data = _load_checks_raw(root)
    by_id = {c.get("id"): c for c in data["checks"]}

    missing = [cid for cid in check_ids if cid not in by_id]
    if missing:
        print(f"Error: unknown check ID(s): {', '.join(missing)}", file=sys.stderr)
        return 1

    today = dt.date.today().isoformat()
    for cid in check_ids:
        entry = by_id[cid]
        chk = ws.checks[cid]
        if manual_status is not None and chk.mode != "manual":
            print(f"Error: '--manual' can only be used on manual check '{cid}' (mode={chk.mode}).", file=sys.stderr)
            return 1

        entry["accepted"] = True
        entry["def_digest"] = engine.def_digest(chk)
        entry["spec_digests"] = engine.spec_digests_for_check(chk)
        if chk.mode == "automated":
            entry["check_files_digest"] = engine.check_files_digest(chk)
        elif manual_status is not None:
            snap: dict[str, Any] = {
                "status": manual_status,
                "date": today,
                "direct_modules_digest": engine.direct_modules_digest(chk),
                "spec_digests": engine.spec_digests_for_check(chk),
                "prompt_digest": engine.prompt_digest(chk),
            }
            if note and note.strip():
                snap["note"] = note.strip()
            entry["manual_signoff"] = snap

    _save_checks_raw(path, data)
    suffix = f" (manual={manual_status})" if manual_status else ""
    print(f"Accepted binding(s): {', '.join(check_ids)}{suffix}")
    return 0


def cmd_tracker_close(
    root: Path,
    *,
    kind: str,
    record_id: str,
    status: str,
    resolution: str,
    spawned: list[str] | None = None,
) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    if _block_on_duplicates(ws):
        return 1

    pool = ws.issues if kind == "issue" else ws.proposals
    rec = pool.get(record_id)
    if rec is None:
        print(f"Error: active {kind} '{record_id}' not found under .agents/atlas/tracker/.", file=sys.stderr)
        return 1

    updates: dict[str, str | list[str]] = {
        "status": status,
        "resolution": resolution.strip(),
    }
    if spawned:
        merged = list(dict.fromkeys([*rec.spawned, *spawned]))
        updates["spawned"] = merged

    text = rec.path.read_text(encoding="utf-8")
    updated = update_frontmatter_fields(text, updates)

    archive_dir = ws.atlas_dir / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    dest = archive_dir / rec.path.name
    dest.write_text(updated, encoding="utf-8")
    rec.path.unlink()

    print(f"Closed {kind} {record_id} ({status}) -> {ws.relpath(dest)}")
    return 0
