"""Data model, flat frontmatter parser, and workspace loader for Atlas."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ID_RE = re.compile(r"^([AMKDIP])(\d{4})$")
REQ_ID_RE = re.compile(r"^(A\d{4}):(R\d+)$")
STAGE_ID_RE = re.compile(r"^(S)(\d+)$")
STANDALONE_FILE_RE = re.compile(r"^([AMKDIP]\d{4})-(.+)\.md$")
CHECK_ID_RE = re.compile(r"^chk-[a-z0-9][a-z0-9-]*$")
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REQ_HEADING_RE = re.compile(r"^##\s+(R\d+):\s*(.+?)\s*$")
STAGE_HEADING_RE = re.compile(r"^##\s+(S\d+):\s*(.+?)\s*$")
META_BULLET_RE = re.compile(r"^-\s+([a-zA-Z0-9_-]+):\s*(.*?)\s*$")


def normalize_relpath(p: str) -> str:
    """Normalize a repository-relative POSIX path."""
    s = p.strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = s.lstrip("/")
    return s


def normalize_path_prefix(p: str) -> str:
    """Normalize a module path prefix (strip trailing / or /**)."""
    s = normalize_relpath(p)
    while s.endswith("/**") or s.endswith("/"):
        if s.endswith("/**"):
            s = s[:-3]
        else:
            s = s[:-1]
    return s


def path_matches_prefix(relpath: str, prefix: str) -> bool:
    """Match whole path segments: src/dsp matches src/dsp/a.py, excludes src/dsp_old."""
    rp = normalize_relpath(relpath)
    px = normalize_path_prefix(prefix)
    if not px:
        return True
    return rp == px or rp.startswith(px + "/")


def _unquote(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        inner = s[1:-1]
        if s[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return s


def _parse_inline_list(raw: str) -> list[str]:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    items: list[str] = []
    cur: list[str] = []
    quote: str | None = None
    escape = False
    for ch in inner:
        if escape:
            cur.append(ch)
            escape = False
            continue
        if quote:
            if ch == "\\" and quote == '"':
                escape = True
            elif ch == quote:
                quote = None
            else:
                cur.append(ch)
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == ",":
            token = "".join(cur).strip()
            if token:
                items.append(_unquote(token))
            cur = []
        else:
            cur.append(ch)
    token = "".join(cur).strip()
    if token:
        items.append(_unquote(token))
    return items


def parse_scalar_or_list(raw: str) -> str | list[str]:
    s = raw.strip()
    if s.startswith("[") and s.endswith("]"):
        return _parse_inline_list(s)
    return _unquote(s)


def as_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    s = str(val).strip()
    return [s] if s else []


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str, int, list[str]]:
    """Parse flat YAML frontmatter delimited by --- lines.

    Returns (metadata, body, body_start_line_1idx, parse_errors).
    """
    lines = text.splitlines()
    errors: list[str] = []
    if not lines or lines[0].strip() != "---":
        return {}, text, 1, ["Missing opening '---' frontmatter delimiter"]

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text, 1, ["Missing closing '---' frontmatter delimiter"]

    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    for lineno, raw in enumerate(lines[1:end_idx], start=2):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_list_key is not None:
            meta[current_list_key].append(_unquote(stripped[2:]))
            continue
        current_list_key = None
        if ":" not in raw:
            errors.append(f"Line {lineno}: invalid frontmatter entry '{stripped}'")
            continue
        key, val = raw.split(":", 1)
        key = key.strip()
        val = val.strip()
        if not val:
            meta[key] = []
            current_list_key = key
        else:
            meta[key] = parse_scalar_or_list(val)

    body_lines = lines[end_idx + 1 :]
    body = "\n".join(body_lines)
    if text.endswith("\n"):
        body += "\n"
    return meta, body, end_idx + 2, errors


def update_frontmatter_fields(text: str, updates: dict[str, str | list[str]]) -> str:
    """Surgically update or insert keys in flat YAML frontmatter."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("Cannot update frontmatter: missing opening '---'")
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("Cannot update frontmatter: missing closing '---'")

    def fmt_val(v: str | list[str]) -> str:
        if isinstance(v, list):
            return "[" + ", ".join(v) + "]"
        if any(ch in v for ch in (":", "#", "\n")) or v != v.strip():
            escaped = v.replace("\\", "\\\\").replace('"', '\\"')
            return f'"{escaped}"'
        return v

    fm_lines = lines[1:end_idx]
    remaining = dict(updates)
    new_fm: list[str] = []
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        if ":" in raw and not raw.lstrip().startswith("- "):
            k = raw.split(":", 1)[0].strip()
            if k in remaining:
                new_fm.append(f"{k}: {fmt_val(remaining.pop(k))}")
                i += 1
                # Skip any existing block-list items for this key
                while i < len(fm_lines) and fm_lines[i].strip().startswith("- "):
                    i += 1
                continue
        new_fm.append(raw)
        i += 1

    for k, v in remaining.items():
        new_fm.append(f"{k}: {fmt_val(v)}")

    out_lines = ["---", *new_fm, "---", *lines[end_idx + 1 :]]
    result = "\n".join(out_lines)
    if text.endswith("\n"):
        result += "\n"
    return result


@dataclass
class Requirement:
    area_id: str
    local_id: str
    title: str
    status: str
    trigger: str
    arch: list[str] | None  # None means inherit from area; list replaces area default
    refs: list[str]
    body: str
    path: Path
    start_line: int
    end_line: int
    parse_errors: list[str] = field(default_factory=list)

    @property
    def full_id(self) -> str:
        return f"{self.area_id}:{self.local_id}"


@dataclass
class Area:
    id: str
    title: str
    status: str
    trigger: str | None
    arch: list[str]
    path: Path
    start_line: int
    end_line: int
    requirements: list[Requirement] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class Module:
    id: str
    title: str
    paths: list[str]
    status: str
    trigger: str | None
    depends_on: list[str]
    forbids: list[str]
    refs: list[str]
    body: str
    path: Path
    end_line: int
    meta: dict[str, Any] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class Contract:
    id: str
    title: str
    status: str
    trigger: str | None
    pointers: list[str]
    refs: list[str]
    body: str
    path: Path
    end_line: int
    meta: dict[str, Any] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class Decision:
    id: str
    title: str
    status: str
    trigger: str | None
    supersedes: list[str]
    refs: list[str]
    body: str
    path: Path
    end_line: int
    meta: dict[str, Any] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class Knowledge:
    topic: str
    title: str
    kind: str
    status: str
    affects: list[str]
    refs: list[str]
    source: str | None
    reproduce: str | None
    body: str
    path: Path
    end_line: int
    meta: dict[str, Any] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class TrackerRecord:
    id: str
    kind: str  # "issue" or "proposal"
    title: str
    status: str
    priority: str | None  # issues only
    resolution: str | None
    affects: list[str]
    refs: list[str]
    spawned: list[str]
    body: str
    path: Path
    archived: bool
    end_line: int
    meta: dict[str, Any] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class RoadmapStage:
    id: str
    title: str
    status: str
    trigger: str
    refs: list[str]
    body: str
    path: Path
    start_line: int
    end_line: int
    parse_errors: list[str] = field(default_factory=list)


@dataclass
class CheckRecord:
    id: str
    mode: str
    tier: str
    reqs: list[str]
    enforces: list[str]
    accepted: bool
    argv: list[str]
    requires: list[str]
    check_files: list[str]
    prompt: str | None
    runbook: str | None
    def_digest: str | None
    check_files_digest: str | None
    spec_digests: dict[str, str]
    manual_signoff: dict[str, Any] | None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class Workspace:
    root: Path
    atlas_dir: Path
    areas: dict[str, Area] = field(default_factory=dict)
    modules: dict[str, Module] = field(default_factory=dict)
    contracts: dict[str, Contract] = field(default_factory=dict)
    decisions: dict[str, Decision] = field(default_factory=dict)
    knowledge: dict[str, Knowledge] = field(default_factory=dict)
    issues: dict[str, TrackerRecord] = field(default_factory=dict)
    proposals: dict[str, TrackerRecord] = field(default_factory=dict)
    archived_files: dict[str, list[Path]] = field(default_factory=dict)
    archived_records: dict[str, TrackerRecord] = field(default_factory=dict)
    roadmap_stages: list[RoadmapStage] = field(default_factory=list)
    roadmap_path: Path | None = None
    checks: dict[str, CheckRecord] = field(default_factory=dict)
    global_inputs: list[str] = field(default_factory=list)
    checks_schema_version: int = 1
    duplicate_ids: dict[str, list[Path]] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)

    def relpath(self, p: Path) -> str:
        return p.resolve().relative_to(self.root.resolve()).as_posix()

    def effective_arch(self, req: Requirement) -> list[str]:
        if req.arch is not None:
            return list(req.arch)
        area = self.areas.get(req.area_id)
        return list(area.arch) if area else []

    def all_requirements(self) -> dict[str, Requirement]:
        out: dict[str, Requirement] = {}
        for area in self.areas.values():
            for req in area.requirements:
                out[req.full_id] = req
        return out

    def superseded_by_map(self) -> dict[str, list[str]]:
        rev: dict[str, list[str]] = {}
        for d in self.decisions.values():
            for old_id in d.supersedes:
                rev.setdefault(old_id, []).append(d.id)
        for v in rev.values():
            v.sort()
        return rev


def find_workspace_root(start: Path | None = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / ".agents" / "atlas").is_dir():
            return candidate
    raise FileNotFoundError(
        "No '.agents/atlas/' workspace found in current directory or parents. "
        "Run 'atlas init' to initialize a workspace."
    )


def _parse_section_blocks(
    lines: list[str],
    heading_re: re.Pattern[str],
    base_line: int,
) -> list[tuple[str, str, dict[str, Any], str, int, int, list[str]]]:
    """Parse ## R#: / ## S#: sections with tight metadata bullets."""
    starts: list[tuple[int, str, str]] = []
    for i, line in enumerate(lines):
        m = heading_re.match(line)
        if m:
            starts.append((i, m.group(1), m.group(2).strip()))

    blocks = []
    for idx, (start_i, sec_id, title) in enumerate(starts):
        end_i = starts[idx + 1][0] if idx + 1 < len(starts) else len(lines)
        sec_lines = lines[start_i + 1 : end_i]
        meta: dict[str, Any] = {}
        errs: list[str] = []
        body_offset = 0
        for j, sline in enumerate(sec_lines):
            if not sline.strip():
                body_offset = j + 1
                break
            bm = META_BULLET_RE.match(sline)
            if bm:
                meta[bm.group(1).strip()] = parse_scalar_or_list(bm.group(2))
                body_offset = j + 1
            else:
                body_offset = j
                break
        body = "\n".join(sec_lines[body_offset:]).strip("\n")
        # Trim trailing blank lines for end_line reporting
        last_nonblank = end_i
        while last_nonblank > start_i + 1 and not lines[last_nonblank - 1].strip():
            last_nonblank -= 1
        blocks.append(
            (
                sec_id,
                title,
                meta,
                body,
                base_line + start_i,
                base_line + last_nonblank - 1,
                errs,
            )
        )
    return blocks


def _record_id_occurrence(
    seen: dict[str, list[Path]], entity_id: str, path: Path
) -> None:
    seen.setdefault(entity_id, [])
    if path not in seen[entity_id]:
        seen[entity_id].append(path)


def _load_tracker_file(path: Path, archived: bool) -> TrackerRecord:
    text = path.read_text(encoding="utf-8")
    meta, body, _, errs = parse_frontmatter(text)
    file_id = ""
    fm = STANDALONE_FILE_RE.match(path.name)
    if fm:
        file_id = fm.group(1)
    rec_id = str(meta.get("id", file_id)).strip()
    if file_id and rec_id and file_id != rec_id:
        errs.append(f"Frontmatter id '{rec_id}' does not match filename prefix '{file_id}'")
    kind = "proposal" if rec_id.startswith("P") else "issue"
    return TrackerRecord(
        id=rec_id,
        kind=kind,
        title=str(meta.get("title", "")).strip(),
        status=str(meta.get("status", "")).strip(),
        priority=str(meta["priority"]).strip() if "priority" in meta else None,
        resolution=str(meta["resolution"]).strip() if "resolution" in meta else None,
        affects=as_list(meta.get("affects")),
        refs=as_list(meta.get("refs")),
        spawned=as_list(meta.get("spawned")),
        body=body.strip(),
        path=path,
        archived=archived,
        end_line=len(text.splitlines()),
        meta=meta,
        parse_errors=errs,
    )


def load_workspace(root: Path, load_archive_bodies: bool = False) -> Workspace:
    atlas_dir = root / ".agents" / "atlas"
    ws = Workspace(root=root, atlas_dir=atlas_dir)
    seen_ids: dict[str, list[Path]] = {}

    # 1. Compass areas
    compass_dir = atlas_dir / "compass"
    if compass_dir.is_dir():
        for path in sorted(compass_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            meta, body, body_line, errs = parse_frontmatter(text)
            fm = STANDALONE_FILE_RE.match(path.name)
            file_id = fm.group(1) if fm else ""
            area_id = str(meta.get("id", file_id)).strip()
            if file_id and area_id and file_id != area_id:
                errs.append(f"Frontmatter id '{area_id}' does not match filename prefix '{file_id}'")
            if area_id:
                _record_id_occurrence(seen_ids, area_id, path)
            reqs: list[Requirement] = []
            for r_id, r_title, r_meta, r_body, s_line, e_line, r_errs in _parse_section_blocks(
                body.splitlines(), REQ_HEADING_RE, body_line
            ):
                req_arch = as_list(r_meta["arch"]) if "arch" in r_meta else None
                reqs.append(
                    Requirement(
                        area_id=area_id,
                        local_id=r_id,
                        title=r_title,
                        status=str(r_meta.get("status", "")).strip(),
                        trigger=str(r_meta.get("trigger", "")).strip(),
                        arch=req_arch,
                        refs=as_list(r_meta.get("refs")),
                        body=r_body,
                        path=path,
                        start_line=s_line,
                        end_line=e_line,
                        parse_errors=r_errs,
                    )
                )
            area = Area(
                id=area_id,
                title=str(meta.get("title", "")).strip(),
                status=str(meta.get("status", "active")).strip() or "active",
                trigger=str(meta["trigger"]).strip() if "trigger" in meta else None,
                arch=as_list(meta.get("arch")),
                path=path,
                start_line=1,
                end_line=len(text.splitlines()),
                requirements=reqs,
                meta=meta,
                parse_errors=errs,
            )
            if area_id and area_id not in ws.areas:
                ws.areas[area_id] = area

    # 2. Architecture (modules, contracts, decisions)
    arch_dir = atlas_dir / "architecture"
    if arch_dir.is_dir():
        for path in sorted(arch_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            meta, body, _, errs = parse_frontmatter(text)
            fm = STANDALONE_FILE_RE.match(path.name)
            file_id = fm.group(1) if fm else ""
            rec_id = str(meta.get("id", file_id)).strip()
            if file_id and rec_id and file_id != rec_id:
                errs.append(f"Frontmatter id '{rec_id}' does not match filename prefix '{file_id}'")
            if rec_id:
                _record_id_occurrence(seen_ids, rec_id, path)
            end_line = len(text.splitlines())
            if rec_id.startswith("M"):
                mod = Module(
                    id=rec_id,
                    title=str(meta.get("title", "")).strip(),
                    paths=[normalize_path_prefix(p) for p in as_list(meta.get("paths"))],
                    status=str(meta.get("status", "accepted")).strip() or "accepted",
                    trigger=str(meta["trigger"]).strip() if "trigger" in meta else None,
                    depends_on=as_list(meta.get("depends-on")),
                    forbids=as_list(meta.get("forbids")),
                    refs=as_list(meta.get("refs")),
                    body=body.strip(),
                    path=path,
                    end_line=end_line,
                    meta=meta,
                    parse_errors=errs,
                )
                if rec_id not in ws.modules:
                    ws.modules[rec_id] = mod
            elif rec_id.startswith("K"):
                contract = Contract(
                    id=rec_id,
                    title=str(meta.get("title", "")).strip(),
                    status=str(meta.get("status", "accepted")).strip() or "accepted",
                    trigger=str(meta["trigger"]).strip() if "trigger" in meta else None,
                    pointers=as_list(meta.get("pointers")),
                    refs=as_list(meta.get("refs")),
                    body=body.strip(),
                    path=path,
                    end_line=end_line,
                    meta=meta,
                    parse_errors=errs,
                )
                if rec_id not in ws.contracts:
                    ws.contracts[rec_id] = contract
            elif rec_id.startswith("D"):
                decision = Decision(
                    id=rec_id,
                    title=str(meta.get("title", "")).strip(),
                    status=str(meta.get("status", "accepted")).strip() or "accepted",
                    trigger=str(meta["trigger"]).strip() if "trigger" in meta else None,
                    supersedes=as_list(meta.get("supersedes")),
                    refs=as_list(meta.get("refs")),
                    body=body.strip(),
                    path=path,
                    end_line=end_line,
                    meta=meta,
                    parse_errors=errs,
                )
                if rec_id not in ws.decisions:
                    ws.decisions[rec_id] = decision
            else:
                ws.parse_errors.append(
                    f"{ws.relpath(path)}: unrecognized architecture ID '{rec_id or path.name}'"
                )

    # 3. Knowledge
    know_dir = atlas_dir / "knowledge"
    if know_dir.is_dir():
        for path in sorted(know_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            meta, body, _, errs = parse_frontmatter(text)
            topic = path.stem
            if "topic" in meta and str(meta["topic"]).strip() != topic:
                errs.append(
                    f"Frontmatter topic '{meta['topic']}' does not match filename '{topic}'"
                )
            ws.knowledge[topic] = Knowledge(
                topic=topic,
                title=str(meta.get("title", "")).strip(),
                kind=str(meta.get("kind", "")).strip(),
                status=str(meta.get("status", "current")).strip() or "current",
                affects=as_list(meta.get("affects")),
                refs=as_list(meta.get("refs")),
                source=str(meta["source"]).strip() if "source" in meta else None,
                reproduce=str(meta["reproduce"]).strip() if "reproduce" in meta else None,
                body=body.strip(),
                path=path,
                end_line=len(text.splitlines()),
                meta=meta,
                parse_errors=errs,
            )

    # 4. Active tracker (issues & proposals)
    tracker_dir = atlas_dir / "tracker"
    if tracker_dir.is_dir():
        for path in sorted(tracker_dir.glob("*.md")):
            rec = _load_tracker_file(path, archived=False)
            if rec.id:
                _record_id_occurrence(seen_ids, rec.id, path)
            if rec.kind == "proposal":
                if rec.id not in ws.proposals:
                    ws.proposals[rec.id] = rec
            else:
                if rec.id not in ws.issues:
                    ws.issues[rec.id] = rec

    # 5. Archive (filenames always scanned for duplicate detection; bodies on demand)
    archive_dir = atlas_dir / "archive"
    if archive_dir.is_dir():
        for path in sorted(archive_dir.glob("*.md")):
            fm = STANDALONE_FILE_RE.match(path.name)
            if fm:
                arc_id = fm.group(1)
                ws.archived_files.setdefault(arc_id, []).append(path)
                _record_id_occurrence(seen_ids, arc_id, path)
                if load_archive_bodies:
                    rec = _load_tracker_file(path, archived=True)
                    if rec.id not in ws.archived_records:
                        ws.archived_records[rec.id] = rec
            elif load_archive_bodies:
                ws.parse_errors.append(
                    f"{ws.relpath(path)}: archived file does not match <ID>-<slug>.md"
                )

    # 6. Optional roadmap.md
    roadmap_path = atlas_dir / "roadmap.md"
    if roadmap_path.is_file():
        ws.roadmap_path = roadmap_path
        text = roadmap_path.read_text(encoding="utf-8")
        for s_id, s_title, s_meta, s_body, s_line, e_line, s_errs in _parse_section_blocks(
            text.splitlines(), STAGE_HEADING_RE, 1
        ):
            ws.roadmap_stages.append(
                RoadmapStage(
                    id=s_id,
                    title=s_title,
                    status=str(s_meta.get("status", "")).strip(),
                    trigger=str(s_meta.get("trigger", "")).strip(),
                    refs=as_list(s_meta.get("refs")),
                    body=s_body,
                    path=roadmap_path,
                    start_line=s_line,
                    end_line=e_line,
                    parse_errors=s_errs,
                )
            )

    # 7. checks.json
    checks_path = atlas_dir / "checks.json"
    if checks_path.is_file():
        try:
            data = json.loads(checks_path.read_text(encoding="utf-8"))
            ws.checks_schema_version = int(data.get("schema_version", 1))
            ws.global_inputs = [
                normalize_path_prefix(p) for p in data.get("global_inputs", [])
            ]
            for item in data.get("checks", []):
                cid = str(item.get("id", "")).strip()
                chk = CheckRecord(
                    id=cid,
                    mode=str(item.get("mode", "")).strip(),
                    tier=str(item.get("tier", "")).strip(),
                    reqs=as_list(item.get("reqs")),
                    enforces=as_list(item.get("enforces")),
                    accepted=bool(item.get("accepted", False)),
                    argv=[str(x) for x in item.get("argv", [])],
                    requires=[str(x) for x in item.get("requires", [])],
                    check_files=[
                        normalize_relpath(str(x)) for x in item.get("check_files", [])
                    ],
                    prompt=item.get("prompt"),
                    runbook=item.get("runbook"),
                    def_digest=item.get("def_digest"),
                    check_files_digest=item.get("check_files_digest"),
                    spec_digests=dict(item.get("spec_digests") or {}),
                    manual_signoff=item.get("manual_signoff"),
                    raw=dict(item),
                )
                if cid:
                    ws.checks[cid] = chk
        except Exception as exc:
            ws.parse_errors.append(f".agents/atlas/checks.json: invalid JSON ({exc})")

    # Record duplicate IDs
    for eid, paths in seen_ids.items():
        if len(paths) > 1:
            ws.duplicate_ids[eid] = sorted(paths)

    return ws


def resolve_module_owner(relpath: str, modules: dict[str, Module]) -> Module | None:
    """Return the active (non-superseded) module with the longest matching path prefix."""
    rp = normalize_relpath(relpath)
    best: tuple[int, str, Module] | None = None
    for mod in modules.values():
        if mod.status == "superseded":
            continue
        for prefix in mod.paths:
            if path_matches_prefix(rp, prefix):
                score = len(prefix)
                if best is None or score > best[0]:
                    best = (score, mod.id, mod)
    return best[2] if best else None
