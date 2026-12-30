"""Core CLI commands for Slice 5a: init, next-id, repair-id, lint."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from atlas_cli.model import (
    CHECK_ID_RE,
    ID_RE,
    KEBAB_RE,
    REQ_ID_RE,
    STAGE_ID_RE,
    STANDALONE_FILE_RE,
    Workspace,
    load_workspace,
    normalize_path_prefix,
    normalize_relpath,
    path_matches_prefix,
    resolve_module_owner,
    update_frontmatter_fields,
)

VALID_AREA_STATUS = {"active", "retired"}
VALID_REQ_STATUS = {"draft", "active", "retired"}
VALID_ARCH_STATUS = {"proposed", "accepted", "superseded"}
VALID_KNOWLEDGE_KIND = {"external", "observed", "runbook"}
VALID_KNOWLEDGE_STATUS = {"current", "stale"}
VALID_ISSUE_STATUS = {"open", "triaged", "resolved", "wontfix"}
VALID_ISSUE_PRIORITY = {"blocker", "normal", "low"}
VALID_PROPOSAL_STATUS = {"open", "accepted", "deferred", "rejected"}
VALID_STAGE_STATUS = {"planned", "active", "done"}
VALID_CHECK_MODE = {"automated", "manual"}
VALID_CHECK_TIER = {"work", "release"}
VALID_MANUAL_STATUS = {"pass", "fail", "skipped"}
INACTIVE_TRIGGER_STATUS = {"wontfix", "rejected", "deferred"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


BUNDLED_SKILLS = (
    "atlas",
    "atlas-compass",
    "atlas-arch",
    "atlas-knowledge",
    "atlas-tracker",
    "atlas-audit",
)


def _find_bundled_skills_dir() -> Path | None:
    here = Path(__file__).resolve()
    for parent in (here.parents[1], here.parents[2]):
        cand = parent / "skills"
        if (cand / "atlas" / "SKILL.md").is_file():
            return cand
    return None


def _find_cli_source_dir() -> Path | None:
    cand = Path(__file__).resolve().parents[1]
    if (cand / "atlas").is_file() and (cand / "atlas_cli").is_dir():
        return cand
    return None


def cmd_install_skills(
    root: Path,
    *,
    target_dir: Path | None = None,
    vendor_cli: bool = False,
    uninstall: bool = False,
) -> int:
    import shutil

    skills_dst = (target_dir if target_dir else root / ".agents" / "skills").resolve()
    vendored_lib = root / ".agents" / "atlas-cli"
    vendored_bin = root / ".agents" / "bin" / "atlas"

    if uninstall:
        removed: list[str] = []
        for skill in BUNDLED_SKILLS:
            d = skills_dst / skill
            if d.exists() or d.is_symlink():
                if d.is_symlink():
                    d.unlink()
                else:
                    shutil.rmtree(d)
                removed.append(skill)
        if vendored_bin.exists() or vendored_bin.is_symlink():
            vendored_bin.unlink()
        if vendored_lib.exists():
            shutil.rmtree(vendored_lib)
        print(
            f"Uninstalled {len(removed)} Atlas skill(s) from {skills_dst}"
            + (" and removed vendored CLI." if not vendored_lib.exists() else ".")
        )
        return 0

    skills_src = _find_bundled_skills_dir()
    if skills_src is None:
        print(
            "Error: bundled skills directory not found alongside the atlas CLI. "
            "Reinstall atlas using install.sh.",
            file=sys.stderr,
        )
        return 1

    skills_dst.mkdir(parents=True, exist_ok=True)
    for skill in BUNDLED_SKILLS:
        src_file = skills_src / skill / "SKILL.md"
        if not src_file.is_file():
            print(f"Error: missing bundled skill file {src_file}", file=sys.stderr)
            return 1
        dst_dir = skills_dst / skill
        if dst_dir.is_symlink():
            dst_dir.unlink()
        elif dst_dir.exists():
            shutil.rmtree(dst_dir)
        dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_dir / "SKILL.md")

    try:
        shown_dst = skills_dst.relative_to(root.resolve()).as_posix()
    except ValueError:
        shown_dst = str(skills_dst)
    print(f"Installed {len(BUNDLED_SKILLS)} flat Atlas skills to {shown_dst}/")

    if vendor_cli:
        cli_src = _find_cli_source_dir()
        if cli_src is None:
            print("Error: CLI source directory not found for --vendor-cli.", file=sys.stderr)
            return 1
        if vendored_lib.exists():
            shutil.rmtree(vendored_lib)
        (vendored_lib / "atlas_cli").mkdir(parents=True, exist_ok=True)
        shutil.copy2(cli_src / "atlas", vendored_lib / "atlas")
        for py in sorted((cli_src / "atlas_cli").glob("*.py")):
            shutil.copy2(py, vendored_lib / "atlas_cli" / py.name)
        vendored_lib.joinpath("atlas").chmod(0o755)

        vendored_bin.parent.mkdir(parents=True, exist_ok=True)
        vendored_bin.write_text(
            '#!/usr/bin/env bash\n'
            'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
            'exec python3 "${SCRIPT_DIR}/../atlas-cli/atlas" "$@"\n',
            encoding="utf-8",
        )
        vendored_bin.chmod(0o755)
        print("Vendored Atlas CLI to .agents/bin/atlas (add .agents/bin to PATH)")

    return 0


def cmd_init(
    root: Path,
    language: str = "English",
    *,
    with_skills: bool = False,
    vendor_cli: bool = False,
) -> int:
    atlas_dir = root / ".agents" / "atlas"
    atlas_dir.mkdir(parents=True, exist_ok=True)

    gitignore = atlas_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("/.cache/\n", encoding="utf-8")

    checks_json = atlas_dir / "checks.json"
    if not checks_json.exists():
        checks_json.write_text(
            json.dumps({"schema_version": 1, "checks": []}, indent=2) + "\n",
            encoding="utf-8",
        )

    agents_md = root / "AGENTS.md"
    pointer_line = "Atlas state lives under `.agents/atlas/`."
    lang_line = f"Repository language: {language}"
    if agents_md.exists():
        content = agents_md.read_text(encoding="utf-8")
        additions: list[str] = []
        if "Repository language:" not in content:
            additions.append(lang_line)
        if ".agents/atlas/" not in content:
            additions.append(pointer_line)
        if additions:
            sep = "\n" if content.endswith("\n") else "\n\n"
            agents_md.write_text(
                content + sep + "\n".join(additions) + "\n", encoding="utf-8"
            )
    else:
        agents_md.write_text(
            f"# AGENTS.md\n\n{lang_line}\n\n{pointer_line}\n", encoding="utf-8"
        )

    print(f"Initialized Atlas workspace at {atlas_dir.relative_to(root).as_posix()}/")
    if with_skills or vendor_cli:
        return cmd_install_skills(root, vendor_cli=vendor_cli)
    return 0


def cmd_next_id(root: Path, kind: str) -> int:
    k = kind.strip().upper()
    if k not in {"A", "M", "K", "D", "I", "P", "S"}:
        print(
            f"Error: invalid ID type '{kind}'. Expected one of: A, M, K, D, I, P, S.",
            file=sys.stderr,
        )
        return 1

    atlas_dir = root / ".agents" / "atlas"
    if not atlas_dir.is_dir():
        print("Error: no '.agents/atlas/' workspace found.", file=sys.stderr)
        return 1

    if k == "S":
        max_num = 0
        roadmap = atlas_dir / "roadmap.md"
        if roadmap.is_file():
            for line in roadmap.read_text(encoding="utf-8").splitlines():
                m = re.match(r"^##\s+S(\d+):", line)
                if m:
                    max_num = max(max_num, int(m.group(1)))
        print(f"S{max_num + 1}")
        return 0

    max_num = 0
    for sub in ("compass", "architecture", "tracker", "archive"):
        d = atlas_dir / sub
        if not d.is_dir():
            continue
        for p in d.glob("*.md"):
            fm = STANDALONE_FILE_RE.match(p.name)
            if fm:
                em = ID_RE.match(fm.group(1))
                if em and em.group(1) == k:
                    max_num = max(max_num, int(em.group(2)))
    print(f"{k}{max_num + 1:04d}")
    return 0


def _find_inbound_references(ws: Workspace, target_id: str) -> list[str]:
    """Scan active + archived Markdown records and checks.json for inbound refs to target_id."""
    hits: list[str] = []

    def check_list(src: str, field_name: str, items: list[str]) -> None:
        for item in items:
            if item == target_id or item.startswith(target_id + ":"):
                hits.append(f"{src} ({field_name}: {item})")

    for area in ws.areas.values():
        src = ws.relpath(area.path)
        if area.trigger == target_id:
            hits.append(f"{src} (trigger: {target_id})")
        check_list(src, "arch", area.arch)
        for req in area.requirements:
            rsrc = f"{src} [{req.full_id}]"
            if req.trigger == target_id:
                hits.append(f"{rsrc} (trigger: {target_id})")
            if req.arch is not None:
                check_list(rsrc, "arch", req.arch)
            check_list(rsrc, "refs", req.refs)

    for mod in ws.modules.values():
        src = ws.relpath(mod.path)
        if mod.trigger == target_id:
            hits.append(f"{src} (trigger: {target_id})")
        check_list(src, "depends-on", mod.depends_on)
        check_list(src, "forbids", mod.forbids)
        check_list(src, "refs", mod.refs)

    for con in ws.contracts.values():
        src = ws.relpath(con.path)
        if con.trigger == target_id:
            hits.append(f"{src} (trigger: {target_id})")
        check_list(src, "refs", con.refs)

    for dec in ws.decisions.values():
        src = ws.relpath(dec.path)
        if dec.trigger == target_id:
            hits.append(f"{src} (trigger: {target_id})")
        check_list(src, "supersedes", dec.supersedes)
        check_list(src, "refs", dec.refs)

    for know in ws.knowledge.values():
        src = ws.relpath(know.path)
        check_list(src, "affects", know.affects)
        check_list(src, "refs", know.refs)

    for rec in (
        list(ws.issues.values())
        + list(ws.proposals.values())
        + list(ws.archived_records.values())
    ):
        src = ws.relpath(rec.path)
        check_list(src, "affects", rec.affects)
        check_list(src, "refs", rec.refs)
        check_list(src, "spawned", rec.spawned)

    for st in ws.roadmap_stages:
        src = f"{ws.relpath(st.path)} [{st.id}]"
        if st.trigger == target_id:
            hits.append(f"{src} (trigger: {target_id})")
        check_list(src, "refs", st.refs)

    for chk in ws.checks.values():
        src = f".agents/atlas/checks.json [{chk.id}]"
        check_list(src, "reqs", chk.reqs)
        check_list(src, "enforces", chk.enforces)
        for rk in chk.spec_digests:
            if rk == target_id or rk.startswith(target_id + ":"):
                hits.append(f"{src} (spec_digests: {rk})")

    return hits


def cmd_repair_id(root: Path, old_path_str: str, new_id: str) -> int:
    new_id = new_id.strip()
    m_new = ID_RE.match(new_id)
    if not m_new:
        print(
            f"Error: invalid new ID '{new_id}'. Expected format like I0005, M0002, A0003.",
            file=sys.stderr,
        )
        return 1

    old_rel = normalize_relpath(old_path_str)
    old_path = (root / old_rel).resolve()
    atlas_root = (root / ".agents" / "atlas").resolve()
    if not old_path.is_file():
        print(f"Error: file not found: {old_rel}", file=sys.stderr)
        return 1
    try:
        old_path.relative_to(atlas_root)
    except ValueError:
        print(
            f"Error: '{old_rel}' is not inside '.agents/atlas/'.",
            file=sys.stderr,
        )
        return 1

    fm = STANDALONE_FILE_RE.match(old_path.name)
    if not fm:
        print(
            f"Error: filename '{old_path.name}' does not match <ID>-<slug>.md.",
            file=sys.stderr,
        )
        return 1

    old_id, slug = fm.group(1), fm.group(2)
    if old_id[0] != new_id[0]:
        print(
            f"Error: cannot change entity prefix from '{old_id[0]}' to '{new_id[0]}'.",
            file=sys.stderr,
        )
        return 1

    ws = load_workspace(root, load_archive_bodies=True)
    # Check that new_id does not already exist anywhere
    existing_ids = (
        set(ws.areas)
        | set(ws.modules)
        | set(ws.contracts)
        | set(ws.decisions)
        | set(ws.issues)
        | set(ws.proposals)
        | set(ws.archived_files)
    )
    if new_id in existing_ids:
        print(
            f"Error: target ID '{new_id}' already exists. Run 'atlas next-id {new_id[0]}'.",
            file=sys.stderr,
        )
        return 1

    new_path = old_path.with_name(f"{new_id}-{slug}.md")
    text = old_path.read_text(encoding="utf-8")
    updated = update_frontmatter_fields(text, {"id": new_id})
    new_path.write_text(updated, encoding="utf-8")
    old_path.unlink()

    inbound = _find_inbound_references(ws, old_id)
    print(f"Repaired ID: {old_id} -> {new_id}")
    print(f"  Renamed: {old_rel} -> {ws.relpath(new_path)}")
    if inbound:
        print(f"  Inbound references to '{old_id}' for human review ({len(inbound)}):")
        for hit in inbound:
            print(f"    - {hit}")
    else:
        print(f"  Inbound references to '{old_id}': none")
    return 0


def _collect_lint_issues(ws: Workspace) -> tuple[list[str], list[str], set[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    hint_topics: set[str] = set()

    def err(msg: str, topic: str | None = None) -> None:
        errors.append(msg)
        if topic:
            hint_topics.add(topic)

    def warn(msg: str, topic: str | None = None) -> None:
        warnings.append(msg)
        if topic:
            hint_topics.add(topic)

    for pe in ws.parse_errors:
        err(pe)

    # Duplicate IDs across active + archive
    for dup_id, paths in sorted(ws.duplicate_ids.items()):
        rels = ", ".join(ws.relpath(p) for p in paths)
        err(f"Duplicate ID {dup_id} in: {rels} (use 'atlas next-id {dup_id[0]}' and 'atlas repair-id')")

    all_reqs = ws.all_requirements()
    all_tracker_ids = set(ws.issues) | set(ws.proposals) | set(ws.archived_files)
    all_entity_ids = (
        set(ws.areas)
        | set(all_reqs)
        | set(ws.modules)
        | set(ws.contracts)
        | set(ws.decisions)
        | set(ws.knowledge)
        | all_tracker_ids
        | {s.id for s in ws.roadmap_stages}
    )

    def tracker_status(tid: str) -> str | None:
        if tid in ws.issues:
            return ws.issues[tid].status
        if tid in ws.proposals:
            return ws.proposals[tid].status
        if tid in ws.archived_records:
            return ws.archived_records[tid].status
        return None

    def validate_trigger(src: str, trigger: str | None, required: bool, active_record: bool, topic: str) -> None:
        if not trigger:
            if required:
                err(f"{src}: missing required 'trigger' (expected user-direct, I####, or P####)", topic)
            return
        if trigger == "user-direct":
            return
        m = ID_RE.match(trigger)
        if not m or m.group(1) not in ("I", "P"):
            err(f"{src}: invalid trigger '{trigger}' (expected user-direct, I####, or P####)", topic)
            return
        if trigger not in all_tracker_ids:
            err(f"{src}: trigger '{trigger}' does not exist in tracker/ or archive/", topic)
            return
        tstat = tracker_status(trigger)
        if active_record and tstat in INACTIVE_TRIGGER_STATUS:
            warn(
                f"{src}: active record uses trigger '{trigger}' whose status is '{tstat}' (prefer 'user-direct')",
                topic,
            )

    def check_ref_target(src: str, field_name: str, target: str, topic: str, allow_superseded_target: bool = False) -> None:
        if target not in all_entity_ids:
            err(f"{src}: {field_name} references unknown ID/topic '{target}'", topic)
            return
        if allow_superseded_target:
            return
        # Archived tracker IDs are valid in refs, affects, spawned
        if target in ws.archived_files:
            return
        if target in ws.areas and ws.areas[target].status == "retired":
            err(f"{src}: {field_name} references retired area '{target}'", topic)
        elif target in all_reqs and all_reqs[target].status == "retired":
            err(f"{src}: {field_name} references retired requirement '{target}'", topic)
        elif target in ws.modules and ws.modules[target].status == "superseded":
            err(f"{src}: {field_name} references superseded module '{target}'", topic)
        elif target in ws.contracts and ws.contracts[target].status == "superseded":
            err(f"{src}: {field_name} references superseded contract '{target}'", topic)
        elif target in ws.decisions and ws.decisions[target].status == "superseded":
            err(f"{src}: {field_name} references superseded decision '{target}'", topic)

    arch_active = bool(ws.modules)

    # 1. Validate Areas & Requirements
    orphan_drafts = 0
    for area in ws.areas.values():
        src = ws.relpath(area.path)
        for pe in area.parse_errors:
            err(f"{src}: {pe}", "compass")
        if not area.title:
            err(f"{src}: missing area 'title'", "compass")
        if area.status not in VALID_AREA_STATUS:
            err(f"{src}: invalid area status '{area.status}'", "compass")
        if area.trigger is not None:
            validate_trigger(src, area.trigger, required=False, active_record=(area.status == "active"), topic="compass")
        if area.status == "retired":
            non_retired = [r.full_id for r in area.requirements if r.status != "retired"]
            if non_retired:
                err(
                    f"{src}: retired area still has non-retired requirements: {', '.join(non_retired)}",
                    "compass",
                )
        for ref in area.arch:
            check_ref_target(src, "arch", ref, "compass")
        seen_r: set[str] = set()
        for req in area.requirements:
            rsrc = f"{src} [{req.full_id}]"
            if req.local_id in seen_r:
                err(f"{rsrc}: duplicate requirement ID in area", "compass")
            seen_r.add(req.local_id)
            if req.status not in VALID_REQ_STATUS:
                err(f"{rsrc}: invalid status '{req.status}' (expected draft, active, or retired)", "compass")
            if req.status == "draft":
                orphan_drafts += 1
            validate_trigger(
                rsrc,
                req.trigger,
                required=True,
                active_record=(req.status == "active"),
                topic="compass",
            )
            eff_arch = ws.effective_arch(req)
            if req.status != "retired":
                for ref in eff_arch:
                    check_ref_target(rsrc, "arch", ref, "compass")
                for ref in req.refs:
                    check_ref_target(rsrc, "refs", ref, "compass")
                if arch_active:
                    eff_mods = [x for x in eff_arch if x in ws.modules and ws.modules[x].status != "superseded"]
                    if not eff_mods:
                        err(f"{rsrc}: Architecture is active but requirement has no effective module in 'arch'", "compass")
                    # Check parent-module mapping whose linked contract points into carved-out child
                    eff_contracts = [ws.contracts[x] for x in eff_arch if x in ws.contracts]
                    for con in eff_contracts:
                        for ptr in con.pointers:
                            ptr_file = normalize_relpath(ptr.split("::", 1)[0])
                            owner = resolve_module_owner(ptr_file, ws.modules)
                            if owner and owner.id not in eff_mods:
                                # Check if owner carves out one of eff_mods
                                for em_id in eff_mods:
                                    em = ws.modules[em_id]
                                    if any(
                                        path_matches_prefix(op, ep) and op != ep
                                        for op in owner.paths
                                        for ep in em.paths
                                    ):
                                        err(
                                            f"{rsrc}: maps to parent {em_id} while linked contract {con.id} "
                                            f"points into carved-out child {owner.id} ({ptr})",
                                            "arch",
                                        )

    # 2. Validate Modules
    prefix_owners: dict[str, list[str]] = {}
    for mod in ws.modules.values():
        src = ws.relpath(mod.path)
        for pe in mod.parse_errors:
            err(f"{src}: {pe}", "arch")
        if not mod.title:
            err(f"{src}: missing module 'title'", "arch")
        if mod.status not in VALID_ARCH_STATUS:
            err(f"{src}: invalid module status '{mod.status}'", "arch")
        if mod.trigger is not None:
            validate_trigger(src, mod.trigger, required=False, active_record=(mod.status == "accepted"), topic="arch")
        if not mod.paths:
            err(f"{src}: module must declare at least one path in 'paths'", "arch")
        for p in mod.paths:
            if p.startswith("!"):
                err(f"{src}: negative glob '{p}' is unsupported", "arch")
                continue
            if mod.status != "superseded":
                prefix_owners.setdefault(p, []).append(mod.id)
                if not (ws.root / p).exists():
                    warn(f"{src}: module path '{p}' does not exist in working tree", "arch")
        if mod.status != "superseded":
            for dep in mod.depends_on:
                check_ref_target(src, "depends-on", dep, "arch")
            for forb in mod.forbids:
                check_ref_target(src, "forbids", forb, "arch")
            for ref in mod.refs:
                check_ref_target(src, "refs", ref, "arch")

    # Identical path prefixes & nested carve-out warnings
    for p, mids in sorted(prefix_owners.items()):
        if len(mids) > 1:
            err(f"Identical module path prefix '{p}' owned by: {', '.join(sorted(mids))}", "arch")
    active_mods = [m for m in ws.modules.values() if m.status != "superseded"]
    for child in active_mods:
        for parent in active_mods:
            if child.id == parent.id:
                continue
            carves = any(
                path_matches_prefix(cp, pp) and cp != pp
                for cp in child.paths
                for pp in parent.paths
            )
            if carves:
                warn(
                    f"⚠ {child.id} carves out paths from {parent.id} — review affected R#, "
                    f"K#### pointers, and add depends-on only if parent uses child",
                    "arch",
                )

    # 3. Validate Contracts
    for con in ws.contracts.values():
        src = ws.relpath(con.path)
        for pe in con.parse_errors:
            err(f"{src}: {pe}", "arch")
        if not con.title:
            err(f"{src}: missing contract 'title'", "arch")
        if con.status not in VALID_ARCH_STATUS:
            err(f"{src}: invalid contract status '{con.status}'", "arch")
        if con.trigger is not None:
            validate_trigger(src, con.trigger, required=False, active_record=(con.status == "accepted"), topic="arch")
        if con.status != "superseded":
            for ref in con.refs:
                check_ref_target(src, "refs", ref, "arch")
            for ptr in con.pointers:
                if "::" in ptr:
                    file_part, sym = ptr.split("::", 1)
                else:
                    file_part, sym = ptr, ""
                target_file = ws.root / normalize_relpath(file_part)
                if not target_file.is_file():
                    warn(f"{src}: contract pointer file not found: {ptr}", "arch")
                elif sym:
                    content = target_file.read_text(encoding="utf-8", errors="replace")
                    if not re.search(rf"(?<![A-Za-z0-9_]){re.escape(sym)}(?![A-Za-z0-9_])", content):
                        warn(f"{src}: contract pointer symbol '{sym}' not found in {file_part}", "arch")

    # 4. Validate Decisions
    for dec in ws.decisions.values():
        src = ws.relpath(dec.path)
        for pe in dec.parse_errors:
            err(f"{src}: {pe}", "arch")
        if not dec.title:
            err(f"{src}: missing decision 'title'", "arch")
        if dec.status not in VALID_ARCH_STATUS:
            err(f"{src}: invalid decision status '{dec.status}'", "arch")
        if dec.trigger is not None:
            validate_trigger(src, dec.trigger, required=False, active_record=(dec.status == "accepted"), topic="arch")
        if "supersedes" in dec.meta and dec.meta["supersedes"] == []:
            warn(f"{src}: omit empty 'supersedes: []'", "arch")
        for old_id in dec.supersedes:
            check_ref_target(src, "supersedes", old_id, "arch", allow_superseded_target=True)
        if dec.status != "superseded":
            for ref in dec.refs:
                check_ref_target(src, "refs", ref, "arch")

    # 5. Validate Knowledge
    for know in ws.knowledge.values():
        src = ws.relpath(know.path)
        for pe in know.parse_errors:
            err(f"{src}: {pe}", "knowledge")
        if not KEBAB_RE.match(know.topic):
            err(f"{src}: Knowledge filename '{know.topic}' must be kebab-case", "knowledge")
        if not know.title:
            err(f"{src}: missing Knowledge 'title'", "knowledge")
        if know.kind not in VALID_KNOWLEDGE_KIND:
            err(f"{src}: invalid Knowledge kind '{know.kind}' (expected external, observed, or runbook)", "knowledge")
        if know.status not in VALID_KNOWLEDGE_STATUS:
            err(f"{src}: invalid Knowledge status '{know.status}'", "knowledge")
        if know.kind == "external" and not know.source:
            err(f"{src}: external Knowledge requires 'source'", "knowledge")
        if know.kind == "observed" and not know.reproduce:
            err(f"{src}: observed Knowledge requires 'reproduce' command", "knowledge")
        for ref in know.affects:
            check_ref_target(src, "affects", ref, "knowledge")
        for ref in know.refs:
            check_ref_target(src, "refs", ref, "knowledge")

    # 6. Validate Tracker (Issues & Proposals)
    untriaged_issues = 0
    for iss in ws.issues.values():
        src = ws.relpath(iss.path)
        for pe in iss.parse_errors:
            err(f"{src}: {pe}", "tracker")
        if not iss.title:
            err(f"{src}: missing issue 'title'", "tracker")
        if iss.status not in VALID_ISSUE_STATUS:
            err(f"{src}: invalid issue status '{iss.status}'", "tracker")
        if iss.status == "open":
            untriaged_issues += 1
        if iss.status in ("resolved", "wontfix"):
            warn(f"{src}: closed issue still in tracker/ (use 'atlas issue close')", "tracker")
        if iss.priority not in VALID_ISSUE_PRIORITY:
            err(f"{src}: invalid issue priority '{iss.priority}' (expected blocker, normal, or low)", "tracker")
        for ref in iss.affects:
            check_ref_target(src, "affects", ref, "tracker")
        for ref in iss.refs:
            check_ref_target(src, "refs", ref, "tracker")
        for ref in iss.spawned:
            check_ref_target(src, "spawned", ref, "tracker")

    for prop in ws.proposals.values():
        src = ws.relpath(prop.path)
        for pe in prop.parse_errors:
            err(f"{src}: {pe}", "tracker")
        if not prop.title:
            err(f"{src}: missing proposal 'title'", "tracker")
        if prop.status not in VALID_PROPOSAL_STATUS:
            err(f"{src}: invalid proposal status '{prop.status}'", "tracker")
        if prop.status in ("accepted", "deferred", "rejected"):
            warn(f"{src}: closed proposal still in tracker/ (use 'atlas proposal close')", "tracker")
        for ref in prop.affects:
            check_ref_target(src, "affects", ref, "tracker")
        for ref in prop.refs:
            check_ref_target(src, "refs", ref, "tracker")
        for ref in prop.spawned:
            check_ref_target(src, "spawned", ref, "tracker")

    # 7. Validate Roadmap
    if ws.roadmap_path:
        seen_s: set[str] = set()
        for st in ws.roadmap_stages:
            src = f"{ws.relpath(st.path)} [{st.id}]"
            if not STAGE_ID_RE.match(st.id):
                err(f"{src}: invalid roadmap stage ID", "compass")
            if st.id in seen_s:
                err(f"{src}: duplicate roadmap stage ID '{st.id}'", "compass")
            seen_s.add(st.id)
            if st.status not in VALID_STAGE_STATUS:
                err(f"{src}: invalid roadmap stage status '{st.status}' (expected planned, active, or done)", "compass")
            validate_trigger(src, st.trigger, required=True, active_record=(st.status != "done"), topic="compass")
            for ref in st.refs:
                check_ref_target(src, "refs", ref, "compass")

    # 8. Validate Checks
    for chk in ws.checks.values():
        src = f".agents/atlas/checks.json [{chk.id}]"
        if not CHECK_ID_RE.match(chk.id):
            err(f"{src}: check ID must match chk-<kebab-slug>", "checks")
        if chk.mode not in VALID_CHECK_MODE:
            err(f"{src}: invalid mode '{chk.mode}' (expected automated or manual)", "checks")
        if chk.tier not in VALID_CHECK_TIER:
            err(f"{src}: invalid tier '{chk.tier}' (expected work or release)", "checks")
        if not chk.reqs and not chk.enforces:
            err(f"{src}: check must link at least one requirement ('reqs') or module ('enforces')", "checks")
        for r in chk.reqs:
            if not REQ_ID_RE.match(r) or r not in all_reqs:
                err(f"{src}: reqs references unknown requirement '{r}'", "checks")
        for m in chk.enforces:
            if m not in ws.modules:
                err(f"{src}: enforces references unknown module '{m}'", "checks")
        if chk.runbook and chk.runbook not in ws.knowledge:
            err(f"{src}: runbook references unknown Knowledge topic '{chk.runbook}'", "checks")
        if chk.mode == "automated":
            if not chk.argv:
                err(f"{src}: automated check requires non-empty 'argv'", "checks")
            if not chk.check_files:
                err(f"{src}: automated check requires non-empty 'check_files'", "checks")
            for cf in chk.check_files:
                if not (ws.root / cf).exists():
                    warn(f"{src}: check_file not found: {cf}", "checks")
                owner = resolve_module_owner(cf, ws.modules)
                if owner is not None:
                    warn(
                        f"{src}: check_file '{cf}' lies inside module {owner.id} paths "
                        f"(inline tests trigger binding-stale on any edit)",
                        "checks",
                    )
        elif chk.mode == "manual":
            if not chk.prompt:
                err(f"{src}: manual check requires 'prompt'", "checks")
            if chk.argv or chk.check_files:
                err(f"{src}: manual check must not define 'argv' or 'check_files'", "checks")
            if chk.manual_signoff is not None:
                ms = chk.manual_signoff
                ms_stat = ms.get("status")
                if ms_stat not in VALID_MANUAL_STATUS:
                    err(f"{src}: invalid manual_signoff.status '{ms_stat}'", "checks")
                ms_date = str(ms.get("date", ""))
                if not DATE_RE.match(ms_date):
                    err(f"{src}: manual_signoff.date must be YYYY-MM-DD (got '{ms_date}')", "checks")
                if ms_stat == "skipped" and not str(ms.get("note", "")).strip():
                    err(f"{src}: manual_signoff with status 'skipped' requires a non-empty 'note'", "checks")

    # 9. Hygiene / partial adoption indicators (informational warnings only)
    referenced_mods: set[str] = set()
    for req in all_reqs.values():
        if req.status != "retired":
            referenced_mods.update(ws.effective_arch(req))
    for chk in ws.checks.values():
        referenced_mods.update(chk.enforces)
    for mod in active_mods:
        referenced_mods.update(mod.forbids)
    for dec in ws.decisions.values():
        if dec.status == "accepted":
            referenced_mods.update(dec.refs)
    orphan_mods = [
        mod for mod in sorted(active_mods, key=lambda x: x.id) if mod.id not in referenced_mods
    ]
    if len(orphan_mods) == 1:
        mod = orphan_mods[0]
        warn(f"Info: orphan module {mod.id} ({mod.title}) — no requirement, enforces, forbids, or decision refs")
    elif len(orphan_mods) > 1:
        ids = ", ".join(m.id for m in orphan_mods)
        warn(f"Info: {len(orphan_mods)} orphan modules ({ids}) — no requirement, enforces, forbids, or decision refs")

    if orphan_drafts:
        warn(f"Info: {orphan_drafts} draft requirement(s) pending review")
    if untriaged_issues >= 5:
        warn(f"Info: {untriaged_issues} untriaged open issue(s)")

    return errors, warnings, hint_topics


def cmd_lint(root: Path) -> int:
    ws = load_workspace(root, load_archive_bodies=True)
    errors, warnings, hint_topics = _collect_lint_issues(ws)

    if errors:
        print(f"Errors ({len(errors)}):")
        for e in errors:
            print(f"  ✗ {e}")
    if warnings:
        print(f"Warnings ({len(warnings)}):")
        for w in warnings:
            print(f"  ! {w}")
    if hint_topics and errors:
        hints = ", ".join(f"atlas guide {t}" for t in sorted(hint_topics))
        print(f"Hint: run {hints} for schema & workflow recipes.")
    if not errors and not warnings:
        print("OK: workspace lint passed with 0 errors, 0 warnings.")
    elif not errors:
        print(f"OK: workspace lint passed with 0 errors, {len(warnings)} warning(s).")
    return 1 if errors else 0
