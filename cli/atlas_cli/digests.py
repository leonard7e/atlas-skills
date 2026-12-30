"""Canonical digest computation, VCS file discovery, and live coverage derivation."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from atlas_cli.model import (
    CheckRecord,
    Module,
    Requirement,
    Workspace,
    normalize_path_prefix,
    normalize_relpath,
    path_matches_prefix,
    resolve_module_owner,
)

EXCLUDED_TOP_DIRS = {
    ".agents",
    ".git",
    ".jj",
    "target",
    "build",
    "dist",
    "node_modules",
    "__pycache__",
    ".venv",
}

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def iter_check_cache_files(directory: Path, check_id: str, suffix: str) -> list[Path]:
    """Return cache files matching exactly '<check_id>-<64 lowercase hex><suffix>'."""
    if not directory.is_dir():
        return []
    prefix = f"{check_id}-"
    prefix_len = len(prefix)
    suffix_len = len(suffix)
    matches: list[Path] = []
    for p in directory.glob(f"{prefix}*{suffix}"):
        if not p.is_file():
            continue
        name = p.name
        if not (name.startswith(prefix) and name.endswith(suffix)):
            continue
        digest_part = name[prefix_len : len(name) - suffix_len]
        if _HEX64_RE.match(digest_part):
            matches.append(p)
    return matches


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_prefixed(data: bytes) -> str:
    return "sha256:" + sha256_hex(data)


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def normalize_text(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    trimmed = [ln.rstrip() for ln in lines]
    while trimmed and not trimmed[0]:
        trimmed.pop(0)
    while trimmed and not trimmed[-1]:
        trimmed.pop()
    return "\n".join(trimmed)


def is_git_repo(root: Path) -> bool:
    res = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=root,
        text=True,
        capture_output=True,
    )
    return res.returncode == 0 and res.stdout.strip() == "true"


def list_repo_files(root: Path) -> list[str]:
    """List tracked + non-ignored working-tree files, always excluding .agents/, .git/, .jj/."""
    files: list[str] = []
    if is_git_repo(root):
        res = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=root,
            text=True,
            capture_output=True,
        )
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                rp = normalize_relpath(line)
                if not rp:
                    continue
                top = rp.split("/", 1)[0]
                if top in (".agents", ".git", ".jj"):
                    continue
                if (root / rp).is_file():
                    files.append(rp)
            return sorted(set(files))

    # Non-VCS fallback
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        kept_dirs = []
        for d in dirnames:
            if d.startswith(".") or d in EXCLUDED_TOP_DIRS:
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fname in filenames:
            rp = normalize_relpath((rel_dir / fname).as_posix())
            top = rp.split("/", 1)[0]
            if top in (".agents", ".git", ".jj"):
                continue
            files.append(rp)
    return sorted(set(files))


def discover_changed_paths(root: Path, base_rev: str | None = None) -> list[str] | None:
    """Return repository-relative changed paths via Git, or None if not a Git repo."""
    if not is_git_repo(root):
        return None
    changed: set[str] = set()

    if base_rev:
        mb = subprocess.run(
            ["git", "merge-base", base_rev, "HEAD"],
            cwd=root,
            text=True,
            capture_output=True,
        )
        diff_base = mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else base_rev
        res_base = subprocess.run(
            ["git", "diff", "--name-only", diff_base],
            cwd=root,
            text=True,
            capture_output=True,
        )
        if res_base.returncode == 0:
            for line in res_base.stdout.splitlines():
                rp = normalize_relpath(line)
                if rp:
                    changed.add(rp)
    else:
        for cmd in (
            ["git", "diff", "--name-only"],
            ["git", "diff", "--cached", "--name-only"],
        ):
            res = subprocess.run(cmd, cwd=root, text=True, capture_output=True)
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    rp = normalize_relpath(line)
                    if rp:
                        changed.add(rp)

    # Include untracked non-ignored files
    res_untracked = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=root,
        text=True,
        capture_output=True,
    )
    if res_untracked.returncode == 0:
        for line in res_untracked.stdout.splitlines():
            rp = normalize_relpath(line)
            if rp:
                changed.add(rp)

    # Always exclude local .agents/atlas/.cache/
    return sorted(
        p for p in changed if not path_matches_prefix(p, ".agents/atlas/.cache")
    )


class DigestEngine:
    """Caches file hashes across checks within a single CLI invocation."""

    def __init__(self, ws: Workspace) -> None:
        self.ws = ws
        self._file_hash_cache: dict[str, str] = {}
        self._repo_files: list[str] | None = None
        self._module_files_cache: dict[str, list[str]] | None = None
        self._reqs = ws.all_requirements()

    def repo_files(self) -> list[str]:
        if self._repo_files is None:
            self._repo_files = list_repo_files(self.ws.root)
        return self._repo_files

    def file_digest(self, relpath: str) -> str | None:
        rp = normalize_relpath(relpath)
        if rp in self._file_hash_cache:
            return self._file_hash_cache[rp]
        full = self.ws.root / rp
        if not full.is_file():
            return None
        h = sha256_prefixed(full.read_bytes())
        self._file_hash_cache[rp] = h
        return h

    def hash_file_set(self, relpaths: list[str]) -> str:
        unique = sorted({normalize_relpath(p) for p in relpaths if p})
        parts: list[bytes] = []
        for rp in unique:
            fh = self.file_digest(rp)
            if fh is None:
                fh = "missing"
            parts.append(f"{rp}\0{fh}\n".encode("utf-8"))
        return sha256_prefixed(b"".join(parts))

    def file_pairs(self, relpaths: list[str]) -> list[list[str]]:
        unique = sorted({normalize_relpath(p) for p in relpaths if p})
        pairs: list[list[str]] = []
        for rp in unique:
            fh = self.file_digest(rp)
            if fh is not None:
                pairs.append([rp, fh])
        return pairs

    def module_owned_files(self, mod_id: str) -> list[str]:
        if self._module_files_cache is None:
            mapping: dict[str, list[str]] = {m: [] for m in self.ws.modules}
            for rp in self.repo_files():
                owner = resolve_module_owner(rp, self.ws.modules)
                if owner is not None:
                    mapping.setdefault(owner.id, []).append(rp)
            for v in mapping.values():
                v.sort()
            self._module_files_cache = mapping
        return list(self._module_files_cache.get(mod_id, []))

    def transitive_depends_on(self, mod_ids: set[str]) -> set[str]:
        visited: set[str] = set()
        stack = list(mod_ids)
        while stack:
            cur = stack.pop()
            if cur in visited or cur not in self.ws.modules:
                continue
            visited.add(cur)
            for dep in self.ws.modules[cur].depends_on:
                if dep not in visited:
                    stack.append(dep)
        return visited

    def global_input_files(self) -> list[str]:
        if not self.ws.global_inputs:
            return []
        matched: set[str] = set()
        all_files = self.repo_files()
        for gp in self.ws.global_inputs:
            prefix = normalize_path_prefix(gp)
            for rp in all_files:
                if path_matches_prefix(rp, prefix):
                    matched.add(rp)
            # Also include exact file if gitignored/unlisted but present
            if (self.ws.root / prefix).is_file():
                matched.add(prefix)
        return sorted(matched)

    def def_digest(self, chk: CheckRecord) -> str:
        payload: dict[str, Any] = {
            "enforces": sorted(chk.enforces),
            "mode": chk.mode,
            "reqs": sorted(chk.reqs),
            "tier": chk.tier,
        }
        if chk.mode == "automated":
            payload["argv"] = list(chk.argv)
            payload["check_files"] = sorted(normalize_relpath(p) for p in chk.check_files)
            payload["requires"] = sorted(chk.requires)
        else:
            payload["prompt"] = normalize_text(chk.prompt or "")
        return sha256_prefixed(canonical_json_bytes(payload))

    def prompt_digest(self, chk: CheckRecord) -> str:
        return sha256_prefixed(normalize_text(chk.prompt or "").encode("utf-8"))

    def spec_digest(self, req_id: str) -> str:
        req = self._reqs.get(req_id)
        if req is None:
            return sha256_prefixed(b"")
        eff = self.ws.effective_arch(req)
        contract_ids = sorted(x for x in eff if x in self.ws.contracts)
        contracts_payload = []
        for cid in contract_ids:
            con = self.ws.contracts[cid]
            contracts_payload.append(
                {
                    "body": normalize_text(con.body),
                    "id": con.id,
                    "title": normalize_text(con.title),
                }
            )
        payload = {
            "body": normalize_text(req.body),
            "contracts": contracts_payload,
            "title": normalize_text(req.title),
        }
        return sha256_prefixed(canonical_json_bytes(payload))

    def spec_digests_for_check(self, chk: CheckRecord) -> dict[str, str]:
        return {r: self.spec_digest(r) for r in sorted(chk.reqs)}

    def direct_module_ids_for_check(self, chk: CheckRecord) -> set[str]:
        mods: set[str] = set(chk.enforces)
        for rid in chk.reqs:
            req = self._reqs.get(rid)
            if req:
                for ref in self.ws.effective_arch(req):
                    if ref in self.ws.modules:
                        mods.add(ref)
        return mods

    def direct_modules_digest(self, chk: CheckRecord) -> str:
        files: set[str] = set()
        for mid in self.direct_module_ids_for_check(chk):
            files.update(self.module_owned_files(mid))
        return self.hash_file_set(sorted(files))

    def automated_code_files(self, chk: CheckRecord) -> list[str]:
        direct_mods = self.direct_module_ids_for_check(chk)
        all_mods = self.transitive_depends_on(direct_mods)
        # For enforcement checks, include forbids target modules
        for em_id in chk.enforces:
            em = self.ws.modules.get(em_id)
            if em:
                all_mods.update(em.forbids)
        files: set[str] = set()
        for mid in all_mods:
            files.update(self.module_owned_files(mid))
        # Contract pointers from linked requirements
        for rid in chk.reqs:
            req = self._reqs.get(rid)
            if req:
                for ref in self.ws.effective_arch(req):
                    con = self.ws.contracts.get(ref)
                    if con:
                        for ptr in con.pointers:
                            fp = normalize_relpath(ptr.split("::", 1)[0])
                            if (self.ws.root / fp).is_file():
                                files.add(fp)
        return sorted(files)

    def check_files_digest(self, chk: CheckRecord) -> str:
        return self.hash_file_set(chk.check_files)

    def composite_digest(self, chk: CheckRecord) -> str:
        payload: dict[str, Any] = {
            "check_files_digest": self.check_files_digest(chk),
            "code_files": self.file_pairs(self.automated_code_files(chk)),
            "def_digest": self.def_digest(chk),
            "spec_digests": self.spec_digests_for_check(chk),
        }
        g_pairs = self.file_pairs(self.global_input_files())
        if g_pairs:
            payload["global_inputs"] = g_pairs
        return sha256_prefixed(canonical_json_bytes(payload))

    def load_receipt(self, check_id: str, composite: str) -> dict[str, Any] | None:
        digest_hex = composite.removeprefix("sha256:")
        rpath = self.ws.atlas_dir / ".cache" / "receipts" / f"{check_id}-{digest_hex}.json"
        if not rpath.is_file():
            return None
        try:
            return json.loads(rpath.read_text(encoding="utf-8"))
        except Exception:
            return None

    def has_older_receipt(self, check_id: str, current_composite: str) -> bool:
        receipts_dir = self.ws.atlas_dir / ".cache" / "receipts"
        cur_name = f"{check_id}-{current_composite.removeprefix('sha256:')}.json"
        for p in iter_check_cache_files(receipts_dir, check_id, ".json"):
            if p.name != cur_name:
                return True
        return False


@dataclass
class CheckEval:
    check: CheckRecord
    def_digest: str
    spec_digests: dict[str, str]
    check_files_digest: str | None = None
    composite_digest: str | None = None
    direct_modules_digest: str | None = None
    prompt_digest: str | None = None
    binding_stale: bool = False
    binding_reasons: list[str] = field(default_factory=list)  # "def", "check_files", "spec"
    drifted_reqs: list[str] = field(default_factory=list)
    code_stale: bool = False
    receipt: dict[str, Any] | None = None
    manual_state: str | None = None  # manual-pass|manual-fail|manual-skipped|manual-pending|manual-stale
    state: str = "bound"  # pass|fail|blocked|bound|code-stale|binding-stale|candidate-pass|candidate|manual-*


def evaluate_check(engine: DigestEngine, chk: CheckRecord) -> CheckEval:
    cur_def = engine.def_digest(chk)
    cur_specs = engine.spec_digests_for_check(chk)
    ev = CheckEval(check=chk, def_digest=cur_def, spec_digests=cur_specs)

    if chk.mode == "automated":
        ev.check_files_digest = engine.check_files_digest(chk)
        ev.composite_digest = engine.composite_digest(chk)
        ev.receipt = engine.load_receipt(chk.id, ev.composite_digest)

        if not chk.accepted:
            if ev.receipt and ev.receipt.get("status") == "pass":
                ev.state = "candidate-pass"
            elif ev.receipt and ev.receipt.get("status") == "fail":
                ev.state = "candidate-fail"
            elif ev.receipt and ev.receipt.get("status") == "blocked":
                ev.state = "blocked"
            else:
                ev.state = "candidate"
            return ev

        # Check accepted binding digests
        if chk.def_digest != cur_def:
            ev.binding_stale = True
            ev.binding_reasons.append("def")
        if chk.check_files_digest != ev.check_files_digest:
            ev.binding_stale = True
            ev.binding_reasons.append("check_files")
        if chk.spec_digests != cur_specs:
            ev.binding_stale = True
            ev.binding_reasons.append("spec")
            for rk in sorted(set(chk.spec_digests) | set(cur_specs)):
                if chk.spec_digests.get(rk) != cur_specs.get(rk):
                    ev.drifted_reqs.append(rk)

        if ev.receipt is not None:
            rstat = ev.receipt.get("status", "")
            if ev.binding_stale:
                ev.state = f"binding-stale ({rstat})"
            else:
                ev.state = rstat
        else:
            has_old = engine.has_older_receipt(chk.id, ev.composite_digest)
            if ev.binding_stale:
                ev.state = "binding-stale"
            elif has_old:
                ev.code_stale = True
                ev.state = "code-stale"
            else:
                ev.state = "bound"
        return ev

    # Manual check
    ev.direct_modules_digest = engine.direct_modules_digest(chk)
    ev.prompt_digest = engine.prompt_digest(chk)
    if not chk.accepted:
        ev.state = "candidate"
        ev.manual_state = "manual-pending"
        return ev

    if chk.def_digest != cur_def:
        ev.binding_stale = True
        ev.binding_reasons.append("def")
    if chk.spec_digests != cur_specs:
        ev.binding_stale = True
        ev.binding_reasons.append("spec")
        for rk in sorted(set(chk.spec_digests) | set(cur_specs)):
            if chk.spec_digests.get(rk) != cur_specs.get(rk):
                ev.drifted_reqs.append(rk)

    ms = chk.manual_signoff
    if ms is None:
        ev.manual_state = "manual-pending"
    else:
        snap_ok = (
            ms.get("direct_modules_digest") == ev.direct_modules_digest
            and dict(ms.get("spec_digests") or {}) == cur_specs
            and ms.get("prompt_digest") == ev.prompt_digest
        )
        if not snap_ok:
            ev.manual_state = "manual-stale"
        else:
            ev.manual_state = f"manual-{ms.get('status', 'pending')}"

    ev.state = "binding-stale" if ev.binding_stale else ev.manual_state
    return ev


def derive_requirement_coverage(req_id: str, evals: dict[str, CheckEval]) -> str:
    """Derive coverage per spec/VERIFICATION.md strict 7-level precedence."""
    linked = [ev for ev in evals.values() if req_id in ev.check.reqs]
    bound = [ev for ev in linked if ev.check.accepted]
    candidates = [ev for ev in linked if not ev.check.accepted]

    if not bound:
        if any(ev.state == "candidate-pass" for ev in candidates):
            return "observed"
        return "unverified"

    def is_failing(ev: CheckEval) -> bool:
        if ev.check.mode == "automated":
            return bool(ev.receipt and ev.receipt.get("status") == "fail")
        return ev.manual_state == "manual-fail"

    def is_intact_pass(ev: CheckEval) -> bool:
        if ev.binding_stale:
            return False
        if ev.check.mode == "automated":
            return bool(ev.receipt and ev.receipt.get("status") == "pass")
        return ev.manual_state == "manual-pass"

    def is_stale_or_blocked_or_skipped(ev: CheckEval) -> bool:
        if ev.binding_stale or ev.code_stale:
            return True
        if ev.check.mode == "automated":
            return bool(ev.receipt and ev.receipt.get("status") == "blocked")
        return ev.manual_state in ("manual-stale", "manual-skipped")

    # Priority 1: failing
    if any(is_failing(ev) for ev in bound):
        return "failing"

    # Priority 2: verified
    if all(is_intact_pass(ev) for ev in bound):
        return "verified"

    # Priority 3: work-ok
    work_bound = [ev for ev in bound if ev.check.tier == "work"]
    if work_bound and all(is_intact_pass(ev) for ev in work_bound):
        return "work-ok"

    # Priority 4: stale
    if any(is_stale_or_blocked_or_skipped(ev) for ev in bound):
        return "stale"

    # Priority 5: bound
    return "bound"
