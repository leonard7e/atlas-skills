"""Read and impact commands for Slice 5b: status, find, show, affected."""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

from atlas_cli.digests import (
    CheckEval,
    DigestEngine,
    derive_requirement_coverage,
    discover_changed_paths,
    evaluate_check,
)
from atlas_cli.model import (
    Module,
    Workspace,
    load_workspace,
    normalize_path_prefix,
    normalize_relpath,
    path_matches_prefix,
    resolve_module_owner,
)


def _evaluate_all_checks(ws: Workspace) -> tuple[DigestEngine, dict[str, CheckEval]]:
    engine = DigestEngine(ws)
    evals = {cid: evaluate_check(engine, chk) for cid, chk in sorted(ws.checks.items())}
    return engine, evals


def _decision_summary(ws: Workspace, dec_id: str, sup_map: dict[str, list[str]]) -> str:
    dec = ws.decisions[dec_id]
    if dec.status == "superseded" and dec_id in sup_map:
        by = ", ".join(sup_map[dec_id])
        return f"{dec.id} [superseded by {by}]: {dec.title}"
    return f"{dec.id} ({dec.title})"


def _print_duplicate_banner(ws: Workspace) -> None:
    if ws.duplicate_ids:
        print("⚠ duplicate IDs detected — run atlas lint")


def cmd_status(
    root: Path,
    *,
    show_issues: bool = False,
    show_failing: bool = False,
    show_stale: bool = False,
    show_unverified: bool = False,
) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    _, evals = _evaluate_all_checks(ws)
    all_reqs = ws.all_requirements()
    active_reqs = {rid: r for rid, r in all_reqs.items() if r.status == "active"}
    cov_map = {rid: derive_requirement_coverage(rid, evals) for rid in sorted(active_reqs)}

    _print_duplicate_banner(ws)

    # Active roadmap stage (1 line)
    active_stages = [s for s in ws.roadmap_stages if s.status == "active"]
    if active_stages:
        stage_str = ", ".join(f"{s.id}: {s.title}" for s in active_stages)
        print(f"Roadmap (active): {stage_str}")

    # Filtered views
    if show_issues:
        blockers = [i for i in ws.issues.values() if i.priority == "blocker"]
        others = [i for i in ws.issues.values() if i.priority != "blocker"]
        print(f"Issues ({len(ws.issues)} active; {len(blockers)} blocker):")
        for iss in sorted(blockers, key=lambda x: x.id) + sorted(others, key=lambda x: x.id):
            print(f"  - {iss.id} [{iss.priority}/{iss.status}]: {iss.title}")
        if ws.proposals:
            print(f"Proposals ({len(ws.proposals)} open):")
            for prop in sorted(ws.proposals.values(), key=lambda x: x.id):
                print(f"  - {prop.id} [{prop.status}]: {prop.title}")
        return 0

    if show_failing:
        failing_reqs = [rid for rid, c in cov_map.items() if c == "failing"]
        failing_chks = [
            ev for ev in evals.values()
            if (ev.check.mode == "automated" and ev.receipt and ev.receipt.get("status") == "fail")
            or ev.manual_state == "manual-fail"
        ]
        print(f"Failing requirements ({len(failing_reqs)}):")
        for rid in failing_reqs:
            print(f"  - {rid} ({active_reqs[rid].title})")
        print(f"Failing checks ({len(failing_chks)}):")
        for ev in failing_chks:
            print(f"  - {ev.check.id} [{ev.state}]")
        return 0

    if show_stale:
        stale_reqs = [rid for rid, c in cov_map.items() if c == "stale"]
        stale_chks = [
            ev for ev in evals.values()
            if ev.binding_stale or ev.code_stale or ev.manual_state == "manual-stale"
        ]
        print(f"Stale requirements ({len(stale_reqs)}):")
        for rid in stale_reqs:
            print(f"  - {rid} ({active_reqs[rid].title})")
        print(f"Stale checks ({len(stale_chks)}):")
        for ev in stale_chks:
            print(f"  - {ev.check.id} [{ev.state}]")
        return 0

    if show_unverified:
        unv_reqs = [
            rid for rid, c in cov_map.items() if c in ("unverified", "observed", "bound")
        ]
        print(f"Unverified/pending requirements ({len(unv_reqs)}):")
        for rid in unv_reqs:
            print(f"  - {rid} [{cov_map[rid]}]: {active_reqs[rid].title}")
        return 0

    # Default compact summary
    active_areas = [a for a in sorted(ws.areas.values(), key=lambda x: x.id) if a.status == "active"]
    active_mods = [m for m in sorted(ws.modules.values(), key=lambda x: x.id) if m.status != "superseded"]

    if active_areas:
        print("Areas: " + ", ".join(f"{a.id} ({a.title})" for a in active_areas))
    if active_mods:
        print("Modules: " + ", ".join(f"{m.id} ({m.title})" for m in active_mods))

    # Exact counts
    draft_count = sum(1 for r in all_reqs.values() if r.status == "draft")
    retired_count = sum(1 for r in all_reqs.values() if r.status == "retired")
    cov_counts = Counter(cov_map.values())
    cov_parts = [f"{k}={cov_counts[k]}" for k in ("verified", "work-ok", "bound", "stale", "failing", "observed", "unverified") if cov_counts[k]]
    print(
        f"Requirements: {len(active_reqs)} active"
        + (f", {draft_count} draft" if draft_count else "")
        + (f", {retired_count} retired" if retired_count else "")
        + (f" ({', '.join(cov_parts)})" if cov_parts else "")
    )

    chk_counts: Counter[str] = Counter()
    for ev in evals.values():
        if ev.binding_stale:
            chk_counts["binding-stale"] += 1
        elif ev.code_stale:
            chk_counts["code-stale"] += 1
        elif ev.check.mode == "automated" and ev.receipt:
            chk_counts[ev.receipt.get("status", "bound")] += 1
        else:
            chk_counts[ev.state] += 1
    if evals:
        chk_summary = ", ".join(f"{k}={v}" for k, v in sorted(chk_counts.items()))
        print(f"Checks ({len(evals)}): {chk_summary}")

    open_issues = len(ws.issues)
    blockers = [i for i in sorted(ws.issues.values(), key=lambda x: x.id) if i.priority == "blocker"]
    open_props = [p for p in sorted(ws.proposals.values(), key=lambda x: x.id) if p.status == "open"]
    if open_issues or open_props:
        print(f"Tracker: {open_issues} active issue(s) ({len(blockers)} blocker), {len(open_props)} open proposal(s)")

    # Lossless risk IDs
    risk_checks = [
        ev for ev in evals.values()
        if ev.binding_stale
        or (ev.check.mode == "automated" and ev.receipt and ev.receipt.get("status") in ("fail", "blocked"))
        or ev.manual_state == "manual-fail"
    ]
    if blockers:
        print("⚠ Blocker issues: " + ", ".join(f"{i.id} ({i.title})" for i in blockers))
    if risk_checks:
        print("⚠ Risk checks: " + ", ".join(f"{ev.check.id} [{ev.state}]" for ev in risk_checks))

    return 0


def cmd_find(root: Path, query: str) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    _print_duplicate_banner(ws)

    tokens = [t.lower() for t in query.split() if t.strip()]
    if not tokens:
        print("Error: query must not be empty.", file=sys.stderr)
        return 1

    def matches(*fields: str) -> bool:
        hay = "\n".join(fields).lower()
        return all(tok in hay for tok in tokens)

    sup_map = ws.superseded_by_map()
    hits: dict[str, list[str]] = defaultdict(list)

    for area in sorted(ws.areas.values(), key=lambda x: x.id):
        if area.status == "retired":
            continue
        if matches(area.id, area.title):
            hits["compass"].append(f"{area.id} ({area.title})")
        for req in area.requirements:
            if req.status == "retired":
                continue
            if matches(req.full_id, req.title, req.body):
                hits["compass"].append(f"{req.full_id} ({req.title})")

    for mod in sorted(ws.modules.values(), key=lambda x: x.id):
        if mod.status == "superseded":
            continue
        if matches(mod.id, mod.title, " ".join(mod.paths), mod.body):
            hits["architecture"].append(f"{mod.id} ({mod.title})")

    for con in sorted(ws.contracts.values(), key=lambda x: x.id):
        if con.status == "superseded":
            continue
        if matches(con.id, con.title, " ".join(con.pointers), con.body):
            hits["architecture"].append(f"{con.id} ({con.title})")

    for dec in sorted(ws.decisions.values(), key=lambda x: x.id):
        if matches(dec.id, dec.title, dec.body):
            hits["decisions"].append(_decision_summary(ws, dec.id, sup_map))

    for know in sorted(ws.knowledge.values(), key=lambda x: x.topic):
        if matches(know.topic, know.title, know.body, know.source or "", know.reproduce or ""):
            hits["knowledge"].append(f"{know.topic} ({know.title}) [{know.kind}]")

    for iss in sorted(ws.issues.values(), key=lambda x: x.id):
        if matches(iss.id, iss.title, iss.body):
            hits["tracker"].append(f"{iss.id} [{iss.priority}/{iss.status}]: {iss.title}")

    for prop in sorted(ws.proposals.values(), key=lambda x: x.id):
        if matches(prop.id, prop.title, prop.body):
            hits["tracker"].append(f"{prop.id} [{prop.status}]: {prop.title}")

    for st in ws.roadmap_stages:
        if matches(st.id, st.title, st.body):
            hits["roadmap"].append(f"{st.id} [{st.status}]: {st.title}")

    total = sum(len(v) for v in hits.values())
    if total == 0:
        print(f"No matches for '{query}'.")
        return 0

    if total > 50:
        counts = ", ".join(f"{k}={len(v)}" for k, v in sorted(hits.items()))
        print(f"Matches for '{query}': {total} total ({counts}).")
        print("Narrow your query with more specific terms or inspect via 'atlas status'.")
        return 0

    for domain, items in hits.items():
        print(f"[{domain}]")
        for item in items:
            print(f"  - {item}")
    return 0


def _related_decisions_and_knowledge(
    ws: Workspace, entity_ids: set[str], sup_map: dict[str, list[str]]
) -> tuple[list[str], list[str]]:
    dec_lines: list[str] = []
    seen_d: set[str] = set()
    for dec in sorted(ws.decisions.values(), key=lambda x: x.id):
        if dec.status == "superseded":
            continue
        if any(r in entity_ids for r in dec.refs):
            if dec.id not in seen_d:
                dec_lines.append(f"{dec.id} ({dec.title})")
                seen_d.add(dec.id)
                for old_id in dec.supersedes:
                    if old_id in ws.decisions and old_id not in seen_d:
                        dec_lines.append(_decision_summary(ws, old_id, sup_map))
                        seen_d.add(old_id)
    know_lines: list[str] = []
    for know in sorted(ws.knowledge.values(), key=lambda x: x.topic):
        if any(a in entity_ids for a in know.affects):
            know_lines.append(f"{know.topic} ({know.title}) [{know.kind}/{know.status}]")
    return dec_lines, know_lines


def cmd_show(root: Path, targets: list[str], summary: bool = False) -> int:
    ws = load_workspace(root, load_archive_bodies=True)
    _, evals = _evaluate_all_checks(ws)
    all_reqs = ws.all_requirements()
    sup_map = ws.superseded_by_map()
    rc = 0

    for idx, raw_t in enumerate(targets):
        t = raw_t.strip()
        if idx > 0:
            print("")

        # Check duplicate ID collision first
        base_id = t.split(":", 1)[0]
        if base_id in ws.duplicate_ids:
            paths = ", ".join(ws.relpath(p) for p in ws.duplicate_ids[base_id])
            print(
                f"Error: ambiguous duplicate ID '{base_id}' found in: {paths}. "
                f"Run 'atlas next-id {base_id[0]}' and 'atlas repair-id'.",
                file=sys.stderr,
            )
            rc = 1
            continue

        # 1. Requirement A####:R#
        if t in all_reqs:
            req = all_reqs[t]
            eff = ws.effective_arch(req)
            cov = derive_requirement_coverage(req.full_id, evals)
            print(f"{req.full_id}: {req.title} [{req.status} | coverage: {cov}]")
            print(f"File: {ws.relpath(req.path)}:{req.start_line}-{req.end_line}")
            print(f"Trigger: {req.trigger}")
            arch_labels = []
            for a in eff:
                if a in ws.modules:
                    arch_labels.append(f"{a} ({ws.modules[a].title}: {', '.join(ws.modules[a].paths)})")
                elif a in ws.contracts:
                    arch_labels.append(f"{a} ({ws.contracts[a].title})")
                else:
                    arch_labels.append(a)
            if arch_labels:
                src_note = "explicit" if req.arch is not None else f"inherited from {req.area_id}"
                print(f"Effective arch ({src_note}): {', '.join(arch_labels)}")
            linked_chks = [ev for ev in evals.values() if req.full_id in ev.check.reqs]
            if linked_chks:
                print(
                    "Checks: "
                    + ", ".join(f"{ev.check.id} ({ev.check.mode}/{ev.check.tier}: {ev.state})" for ev in linked_chks)
                )
            decs, knows = _related_decisions_and_knowledge(ws, {req.full_id, req.area_id, *eff}, sup_map)
            if decs:
                print("Decisions: " + "; ".join(decs))
            if knows:
                print("Knowledge: " + "; ".join(knows))
            if req.body:
                print("\n" + req.body)
            continue

        # 2. Area A####
        if t in ws.areas:
            area = ws.areas[t]
            print(f"{area.id}: {area.title} [{area.status}]")
            print(f"File: {ws.relpath(area.path)}:{area.start_line}-{area.end_line}")
            if area.arch:
                print(f"Default arch: {', '.join(area.arch)}")
            for req in area.requirements:
                cov = derive_requirement_coverage(req.full_id, evals)
                if req.status == "retired":
                    print(f"  - {req.full_id} [retired]: {req.title}")
                elif summary:
                    print(f"  - {req.full_id} [{req.status} | {cov}]: {req.title} (L{req.start_line}-{req.end_line})")
                else:
                    eff = ws.effective_arch(req)
                    print(f"\n## {req.local_id}: {req.title} [{req.status} | {cov}] (L{req.start_line}-{req.end_line})")
                    print(f"- trigger: {req.trigger} | effective arch: {', '.join(eff) if eff else 'none'}")
                    if req.body:
                        print(req.body)
            continue

        # 3. Module M####
        if t in ws.modules:
            mod = ws.modules[t]
            print(f"{mod.id}: {mod.title} [{mod.status}]")
            print(f"File: {ws.relpath(mod.path)}:1-{mod.end_line}")
            print(f"Paths: {', '.join(mod.paths)}")
            if mod.depends_on:
                print("Depends-on: " + ", ".join(mod.depends_on))
            if mod.forbids:
                print("Forbids: " + ", ".join(mod.forbids))
            rev_deps = [m.id for m in sorted(ws.modules.values(), key=lambda x: x.id) if mod.id in m.depends_on and m.status != "superseded"]
            if rev_deps:
                print("Dependents: " + ", ".join(rev_deps))
            decs, knows = _related_decisions_and_knowledge(ws, {mod.id}, sup_map)
            if decs:
                print("Decisions: " + "; ".join(decs))
            if knows:
                print("Knowledge: " + "; ".join(knows))
            if mod.body:
                print("\n" + mod.body)
            continue

        # 4. Contract K####
        if t in ws.contracts:
            con = ws.contracts[t]
            print(f"{con.id}: {con.title} [{con.status}]")
            print(f"File: {ws.relpath(con.path)}:1-{con.end_line}")
            if con.pointers:
                print("Pointers: " + ", ".join(con.pointers))
            linked_reqs = [r.full_id for r in sorted(all_reqs.values(), key=lambda x: x.full_id) if con.id in ws.effective_arch(r) and r.status != "retired"]
            if linked_reqs:
                print("Linked requirements: " + ", ".join(linked_reqs))
            if con.body:
                print("\n" + con.body)
            continue

        # 5. Decision D####
        if t in ws.decisions:
            dec = ws.decisions[t]
            if dec.status == "superseded" and dec.id in sup_map:
                print(_decision_summary(ws, dec.id, sup_map))
            else:
                print(f"{dec.id}: {dec.title} [{dec.status}]")
            print(f"File: {ws.relpath(dec.path)}:1-{dec.end_line}")
            if dec.supersedes:
                print("Supersedes: " + ", ".join(_decision_summary(ws, oid, sup_map) for oid in dec.supersedes if oid in ws.decisions))
            if dec.refs:
                print("Refs: " + ", ".join(dec.refs))
            if dec.body:
                print("\n" + dec.body)
            continue

        # 6. Knowledge topic
        if t in ws.knowledge:
            know = ws.knowledge[t]
            print(f"{know.topic}: {know.title} [{know.kind}/{know.status}]")
            print(f"File: {ws.relpath(know.path)}:1-{know.end_line}")
            if know.source:
                print(f"Source: {know.source}")
            if know.reproduce:
                print(f"Reproduce: {know.reproduce}")
            if know.affects:
                print("Affects: " + ", ".join(know.affects))
            if know.body:
                print("\n" + know.body)
            continue

        # 7. Active or archived Issue / Proposal
        rec = ws.issues.get(t) or ws.proposals.get(t) or ws.archived_records.get(t)
        if rec is not None:
            loc = "archived" if rec.archived else "active"
            extra = f"priority: {rec.priority} | " if rec.priority else ""
            print(f"{rec.id}: {rec.title} [{extra}{rec.status} | {loc}]")
            print(f"File: {ws.relpath(rec.path)}:1-{rec.end_line}")
            if rec.resolution:
                print(f"Resolution: {rec.resolution}")
            if rec.affects:
                print("Affects: " + ", ".join(rec.affects))
            if rec.refs:
                print("Refs: " + ", ".join(rec.refs))
            if rec.spawned:
                print("Spawned: " + ", ".join(rec.spawned))
            if rec.body:
                print("\n" + rec.body)
            continue

        # 8. Roadmap stage S#
        stage = next((s for s in ws.roadmap_stages if s.id == t), None)
        if stage is not None:
            print(f"{stage.id}: {stage.title} [{stage.status}]")
            print(f"File: {ws.relpath(stage.path)}:{stage.start_line}-{stage.end_line}")
            print(f"Trigger: {stage.trigger}")
            if stage.refs:
                print("Refs: " + ", ".join(stage.refs))
            if stage.body:
                print("\n" + stage.body)
            continue

        # 9. Check chk-<slug> (CLI-only, no file/line range)
        if t in evals:
            ev = evals[t]
            chk = ev.check
            print(f"{chk.id} [{chk.mode}/{chk.tier} | accepted={str(chk.accepted).lower()} | state: {ev.state}]")
            if chk.reqs:
                print("Reqs: " + ", ".join(chk.reqs))
            if chk.enforces:
                print("Enforces: " + ", ".join(chk.enforces))
            if chk.mode == "automated":
                print("Argv: " + " ".join(chk.argv))
                print("Check files: " + ", ".join(chk.check_files))
                if chk.requires:
                    print("Requires: " + ", ".join(chk.requires))
            else:
                print(f"Prompt: {chk.prompt}")
                if chk.manual_signoff:
                    ms = chk.manual_signoff
                    print(f"Manual signoff: {ms.get('status')} ({ms.get('date')})" + (f" — {ms.get('note')}" if ms.get("note") else ""))
            if chk.runbook:
                print(f"Runbook: {chk.runbook}")
            if ev.binding_stale:
                print(f"⚠ Binding drift: {', '.join(ev.binding_reasons)}" + (f" (reqs: {', '.join(ev.drifted_reqs)})" if ev.drifted_reqs else ""))
            if ev.receipt:
                print(f"Receipt: status={ev.receipt.get('status')} exit_code={ev.receipt.get('exit_code')} log={ev.receipt.get('log_path')}")
            continue

        print(f"Error: unknown ID or topic '{t}'.", file=sys.stderr)
        rc = 1

    return rc


def _expand_scope(ws: Workspace, scope_ids: list[str], engine: DigestEngine) -> tuple[set[str], list[str]]:
    """Expand --scope IDs (M####, K####, A####, A####:R#) into allowed file paths."""
    allowed: set[str] = set()
    errors: list[str] = []
    all_reqs = ws.all_requirements()

    def add_mod_scope(mid: str) -> None:
        allowed.update(engine.module_owned_files(mid))
        for chk in ws.checks.values():
            if mid in chk.enforces or any(
                mid in ws.effective_arch(all_reqs[r]) for r in chk.reqs if r in all_reqs
            ):
                allowed.update(chk.check_files)

    def add_req_scope(rid: str) -> None:
        req = all_reqs[rid]
        for ref in ws.effective_arch(req):
            if ref in ws.modules:
                allowed.update(engine.module_owned_files(ref))
            elif ref in ws.contracts:
                for ptr in ws.contracts[ref].pointers:
                    allowed.add(normalize_relpath(ptr.split("::", 1)[0]))
        for chk in ws.checks.values():
            if rid in chk.reqs:
                allowed.update(chk.check_files)

    for sid in scope_ids:
        if sid in ws.modules:
            add_mod_scope(sid)
        elif sid in ws.contracts:
            con = ws.contracts[sid]
            for ptr in con.pointers:
                allowed.add(normalize_relpath(ptr.split("::", 1)[0]))
            for req in all_reqs.values():
                if sid in ws.effective_arch(req):
                    for ref in ws.effective_arch(req):
                        if ref in ws.modules:
                            allowed.update(engine.module_owned_files(ref))
            for chk in ws.checks.values():
                if any(sid in ws.effective_arch(all_reqs[r]) for r in chk.reqs if r in all_reqs):
                    allowed.update(chk.check_files)
        elif sid in ws.areas:
            for req in ws.areas[sid].requirements:
                if req.status != "retired":
                    add_req_scope(req.full_id)
        elif sid in all_reqs:
            add_req_scope(sid)
        else:
            errors.append(f"unknown scope ID '{sid}'")

    return allowed, errors


def _format_grouped_paths(paths: list[str], details: bool) -> list[str]:
    if details or len(paths) <= 8:
        return paths
    by_dir: dict[str, int] = Counter()
    for p in paths:
        parent = p.rsplit("/", 1)[0] if "/" in p else "."
        by_dir[parent] += 1
    return [f"{d}/ ({n} file(s))" for d, n in sorted(by_dir.items())]


def cmd_affected(
    root: Path,
    *,
    paths_arg: list[str] | None,
    base_rev: str | None = None,
    scope_ids: list[str] | None = None,
    depth: int = 1,
    summary: bool = False,
    details: bool = False,
) -> int:
    ws = load_workspace(root, load_archive_bodies=False)
    engine, evals = _evaluate_all_checks(ws)
    sup_map = ws.superseded_by_map()
    all_reqs = ws.all_requirements()

    # Resolve paths (default to changed)
    use_changed = not paths_arg or paths_arg == ["changed"]
    if use_changed:
        changed = discover_changed_paths(root, base_rev=base_rev)
        if changed is None:
            print(
                "Error: '--paths changed' requires a Git repository. "
                "Pass explicit '--paths <path...>' in non-VCS directories.",
                file=sys.stderr,
            )
            return 1
    else:
        changed = sorted({normalize_relpath(p) for p in paths_arg if p.strip()})

    _print_duplicate_banner(ws)

    # Categorize paths
    atlas_edits = [p for p in changed if path_matches_prefix(p, ".agents/atlas")]
    non_atlas = [p for p in changed if not path_matches_prefix(p, ".agents/atlas")]

    registered_check_files: set[str] = set()
    for chk in ws.checks.values():
        registered_check_files.update(chk.check_files)

    global_input_hits = [
        p for p in non_atlas if any(path_matches_prefix(p, gp) for gp in ws.global_inputs)
    ]
    touched_mods: dict[str, list[str]] = defaultdict(list)
    unmapped: list[str] = []
    for p in non_atlas:
        owner = resolve_module_owner(p, ws.modules)
        if owner is not None:
            touched_mods[owner.id].append(p)
        elif p not in registered_check_files and p not in global_input_hits:
            unmapped.append(p)

    # Downstream depends-on up to depth
    downstream_by_depth: dict[int, set[str]] = {}
    frontier = set(touched_mods.keys())
    seen_mods = set(frontier)
    for d in range(1, max(depth, 0) + 1):
        nxt: set[str] = set()
        for mod in ws.modules.values():
            if mod.status == "superseded" or mod.id in seen_mods:
                continue
            if any(dep in frontier for dep in mod.depends_on):
                nxt.add(mod.id)
        if not nxt:
            break
        downstream_by_depth[d] = nxt
        seen_mods.update(nxt)
        frontier = nxt

    # Modules whose forbids targets a touched module
    forbids_watchers = sorted(
        m.id
        for m in ws.modules.values()
        if m.status != "superseded" and any(t in touched_mods for t in m.forbids)
    )

    # Boundary pointer hits
    pointer_hits: list[str] = []
    touched_contracts: set[str] = set()
    for con in sorted(ws.contracts.values(), key=lambda x: x.id):
        if con.status == "superseded":
            continue
        for ptr in con.pointers:
            fp = normalize_relpath(ptr.split("::", 1)[0])
            if fp in non_atlas:
                pointer_hits.append(f"{con.id} ({con.title}) -> {ptr}")
                touched_contracts.add(con.id)

    # Affected requirements (from touched/downstream modules, touched contracts, or drifted spec_digests)
    rel_mods = set(touched_mods.keys())
    for s in downstream_by_depth.values():
        rel_mods.update(s)
    affected_reqs: set[str] = set()
    for req in all_reqs.values():
        if req.status == "retired":
            continue
        eff = set(ws.effective_arch(req))
        if eff & rel_mods or eff & touched_contracts:
            affected_reqs.add(req.full_id)
    for ev in evals.values():
        affected_reqs.update(ev.drifted_reqs)

    # Print touched modules & downstream
    if touched_mods:
        print(
            "Touched modules: "
            + ", ".join(f"{mid} ({ws.modules[mid].title})" for mid in sorted(touched_mods))
        )
        if not summary:
            for mid in sorted(touched_mods):
                for fp in _format_grouped_paths(touched_mods[mid], details):
                    print(f"  {mid}: {fp}")
    else:
        print("Touched modules: none")

    if downstream_by_depth:
        flat_ds = sorted({m for s in downstream_by_depth.values() for m in s})
        print(
            f"Downstream dependents (depth<={depth}): "
            + ", ".join(f"{mid} ({ws.modules[mid].title})" for mid in flat_ds)
        )
    if forbids_watchers:
        print(
            "Forbids watchers: "
            + ", ".join(f"{mid} ({ws.modules[mid].title})" for mid in forbids_watchers)
        )

    if affected_reqs:
        print("Affected requirements:")
        for rid in sorted(affected_reqs):
            r = all_reqs.get(rid)
            if r:
                cov = derive_requirement_coverage(rid, evals)
                print(f"  - {rid} ({r.title}) [{cov}]")

    # Decisions & Knowledge
    entity_scope = rel_mods | set(forbids_watchers) | touched_contracts | affected_reqs
    decs, knows = _related_decisions_and_knowledge(ws, entity_scope, sup_map)
    if decs:
        print("Decisions: " + "; ".join(decs))
    if knows:
        print("Knowledge: " + "; ".join(knows))

    if global_input_hits:
        print("Global inputs: " + ", ".join(global_input_hits))
    if unmapped and not summary:
        print("Unmapped paths: " + ", ".join(_format_grouped_paths(unmapped, details)))
    elif unmapped:
        print(f"Unmapped paths: {len(unmapped)} file(s)")

    # Attention markers (⚠)
    if pointer_hits:
        print("⚠ Boundary pointer files changed:")
        for ph in pointer_hits:
            print(f"  - {ph}")

    if atlas_edits:
        print("⚠ Tracked Atlas files changed:")
        for ae in atlas_edits:
            print(f"  - {ae}")

    if scope_ids:
        allowed, scope_errs = _expand_scope(ws, scope_ids, engine)
        if scope_errs:
            print("Error: " + "; ".join(scope_errs), file=sys.stderr)
            return 1
        out_of_scope = [p for p in non_atlas if p not in allowed]
        if out_of_scope:
            print(f"⚠ Edits outside --scope {' '.join(scope_ids)}:")
            for op in _format_grouped_paths(out_of_scope, details):
                print(f"  - {op}")

    # Global check drift evaluation
    binding_stale = [ev for ev in evals.values() if ev.binding_stale]
    code_stale = [ev for ev in evals.values() if ev.code_stale and not ev.binding_stale]
    failing = [
        ev for ev in evals.values()
        if (ev.check.mode == "automated" and ev.receipt and ev.receipt.get("status") == "fail")
        or ev.manual_state == "manual-fail"
    ]
    blocked = [
        ev for ev in evals.values()
        if ev.check.mode == "automated" and ev.receipt and ev.receipt.get("status") == "blocked"
    ]
    manual_stale = [ev for ev in evals.values() if ev.manual_state == "manual-stale"]
    bound_affected = [
        ev for ev in evals.values()
        if ev.state == "bound"
        and (
            bool(set(ev.check.reqs) & affected_reqs)
            or bool(set(ev.check.enforces) & (rel_mods | set(forbids_watchers)))
            or bool(global_input_hits)
        )
    ]

    if binding_stale:
        reasons_all = {r for ev in binding_stale for r in ev.binding_reasons}
        if "check_files" in reasons_all and "spec" in reasons_all:
            label = "⚠ check files / spec modified"
        elif "check_files" in reasons_all:
            label = "⚠ check files modified"
        elif "spec" in reasons_all:
            label = "⚠ spec modified"
        else:
            label = "⚠ check definition modified"
        print(f"{label} ({len(binding_stale)} binding-stale check(s)):")
        for ev in binding_stale:
            detail = ", ".join(ev.binding_reasons)
            if ev.drifted_reqs:
                detail += f" [{', '.join(ev.drifted_reqs)}]"
            print(f"  - {ev.check.id}: {ev.state} ({detail})")

    if failing:
        print(f"⚠ Failing checks ({len(failing)}): " + ", ".join(f"{ev.check.id} [{ev.state}]" for ev in failing))
    if blocked:
        print(f"⚠ Blocked checks ({len(blocked)}): " + ", ".join(ev.check.id for ev in blocked))
    if code_stale:
        print(f"⚠ Code-stale checks ({len(code_stale)}): " + ", ".join(ev.check.id for ev in code_stale))
    if manual_stale:
        print(f"⚠ Expired manual sign-offs ({len(manual_stale)}): " + ", ".join(ev.check.id for ev in manual_stale))
    if bound_affected:
        print(f"⚠ Affected unrun bound checks ({len(bound_affected)}): " + ", ".join(ev.check.id for ev in bound_affected))

    return 0
