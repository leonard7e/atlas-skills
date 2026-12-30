"""Argument parsing and command dispatch for the unified `atlas` CLI."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from atlas_cli import __version__
from atlas_cli.commands_core import (
    cmd_init,
    cmd_install_skills,
    cmd_lint,
    cmd_next_id,
    cmd_repair_id,
)
from atlas_cli.commands_read import cmd_affected, cmd_find, cmd_log, cmd_show, cmd_status
from atlas_cli.commands_write import (
    cmd_accept,
    cmd_check_add,
    cmd_check_global_inputs,
    cmd_check_remove,
    cmd_check_set,
    cmd_run_checks,
    cmd_tracker_close,
)
from atlas_cli.guides import TOPIC_SUMMARIES, cmd_guide
from atlas_cli.model import find_workspace_root


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atlas",
        description=(
            "Unified Atlas CLI for durable, ID-addressed project state under .agents/atlas/.\n"
            "Edit Markdown files directly with `atlas next-id` + `atlas lint`; "
            "manage checks.json strictly via CLI commands."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"atlas {__version__}")
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Repository root containing .agents/atlas/ (defaults to CWD or nearest parent)",
    )

    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p_init = sub.add_parser(
        "init",
        help="Initialize .agents/atlas/ workspace, .gitignore, checks.json, and AGENTS.md pointer",
    )
    p_init.add_argument(
        "--language",
        default="English",
        help="Repository language recorded in AGENTS.md (default: English)",
    )
    p_init.add_argument(
        "--with-skills",
        action="store_true",
        help="Also copy the 6 flat Atlas skills into .agents/skills/ for repo-local discovery",
    )
    p_init.add_argument(
        "--vendor-cli",
        action="store_true",
        help="Also vendor the stdlib atlas CLI into .agents/bin/atlas (implies --with-skills)",
    )

    p_inst = sub.add_parser(
        "install-skills",
        help="Copy the 6 flat Atlas skills into the current repository's .agents/skills/",
    )
    p_inst.add_argument(
        "--target",
        type=Path,
        default=None,
        help="Target skills directory (default: <repo>/.agents/skills)",
    )
    p_inst.add_argument(
        "--vendor-cli",
        action="store_true",
        help="Also vendor the stdlib atlas CLI into <repo>/.agents/bin/atlas",
    )
    p_inst.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove installed Atlas skills (and vendored CLI if present) without touching .agents/atlas/",
    )

    p_status = sub.add_parser(
        "status",
        help="Compact workspace summary with active roadmap stage, counts, and lossless risk IDs",
    )
    p_status.add_argument("--summary", action="store_true", help="Compact summary (default)")
    p_status.add_argument("--issues", action="store_true", help="List active issues and open proposals")
    p_status.add_argument("--failing", action="store_true", help="List failing requirements and checks")
    p_status.add_argument("--stale", action="store_true", help="List stale requirements and checks")
    p_status.add_argument("--unverified", action="store_true", help="List unverified, observed, and bound requirements")
    p_status.add_argument("--scope", nargs="+", default=None, help="Filter to scope ID(s) (A####, A####:R#, M####, K####)")
    p_status.add_argument("--match", default=None, help="Case-insensitive regex filter on ID/title")

    p_find = sub.add_parser(
        "find",
        help="Case-insensitive tokenized AND search (or --regex) across active records and superseded decision tombstones",
    )
    p_find.add_argument("query", nargs="+", help="Search terms or regular expression (with --regex)")
    p_find.add_argument(
        "--domain",
        nargs="+",
        default=None,
        help="Restrict search to domain(s): compass, architecture (arch), decisions, knowledge, tracker, roadmap",
    )
    p_find.add_argument("-E", "--regex", action="store_true", help="Interpret query as a case-insensitive regex")
    p_find.add_argument("--all", dest="show_all", action="store_true", help="List all matches even above 50")

    p_show = sub.add_parser(
        "show",
        help="Show full record(s) with file path/line ranges, neighbors, coverage, or live check status",
    )
    p_show.add_argument("targets", nargs="+", metavar="<id|topic>", help="Entity ID(s), chk-<slug>, or Knowledge topic(s)")
    p_show.add_argument("--summary", action="store_true", help="Omit requirement bodies when showing an area")
    p_show.add_argument("--match", default=None, help="Filter displayed R# sections inside an area by regex")

    p_log = sub.add_parser(
        "log",
        help="Inspect cached automated check logs selectively (default: safe 40-line / 4-KiB tail)",
    )
    p_log.add_argument("check_id", metavar="<chk-id>", help="Automated check ID")
    p_log.add_argument("--match", default=None, help="Case-insensitive regex filter (prints 1-based line numbers)")
    p_log.add_argument("-C", "--context", type=int, default=0, help="Context lines around each --match hit (default: 0)")
    p_log.add_argument("--max-matches", type=int, default=None, help="Limit --match to the first N matching lines (before -C context)")
    p_log.add_argument("--count", action="store_true", help="Print only the count of matching/selected lines")
    p_log.add_argument("--tail", type=int, default=None, help="Show last N matching/selected lines")
    p_log.add_argument("--head", type=int, default=None, help="Show first N matching/selected lines")
    p_log.add_argument("--lines", dest="lines_range", default=None, help="1-based inclusive line range START:END")

    p_aff = sub.add_parser(
        "affected",
        help="Analyze touched modules, downstream impact, drift markers, and --scope violations",
    )
    p_aff.add_argument("--paths", nargs="+", default=None, help="Explicit paths or 'changed' (default: changed)")
    p_aff.add_argument("--base", default=None, help="Base VCS revision for merge-base diff + working tree")
    p_aff.add_argument("--scope", nargs="+", default=None, help="Audit boundary: flag edits outside these IDs (M####, K####, A####, A####:R#) without filtering output")
    p_aff.add_argument("--depth", type=int, default=1, help="Downstream depends-on display depth (default: 1)")
    p_aff.add_argument("--summary", action="store_true", help="Omit file lists")
    p_aff.add_argument("--details", action="store_true", help="Enumerate all affected files without grouping")

    # check subcommands
    p_check = sub.add_parser("check", help="Manage checks.json definitions (CLI-only)")
    chk_sub = p_check.add_subparsers(dest="check_cmd", metavar="<action>")

    p_cadd = chk_sub.add_parser("add", help="Register a candidate check (accepted: false)")
    p_cadd.add_argument("check_id", help="Check ID (chk-<kebab-slug>)")
    p_cadd.add_argument("--mode", required=True, choices=["automated", "manual"])
    p_cadd.add_argument("--tier", required=True, choices=["work", "release"])
    p_cadd.add_argument("--reqs", nargs="*", default=[])
    p_cadd.add_argument("--enforces", nargs="*", default=[])
    p_cadd.add_argument("--argv", nargs="+", default=[])
    p_cadd.add_argument("--check-files", nargs="+", default=[])
    p_cadd.add_argument("--requires", nargs="+", default=[])
    p_cadd.add_argument("--prompt", default=None)
    p_cadd.add_argument("--runbook", default=None)

    p_cset = chk_sub.add_parser("set", help="Modify an existing check without updating accepted digests")
    p_cset.add_argument("check_id", help="Check ID (chk-<kebab-slug>)")
    p_cset.add_argument("--tier", choices=["work", "release"], default=None)
    p_cset.add_argument("--reqs", nargs="*", default=None)
    p_cset.add_argument("--enforces", nargs="*", default=None)
    p_cset.add_argument("--argv", nargs="+", default=None)
    p_cset.add_argument("--check-files", nargs="+", default=None)
    p_cset.add_argument("--requires", nargs="*", default=None)
    p_cset.add_argument("--prompt", default=None)
    p_cset.add_argument("--runbook", default=None)

    p_crm = chk_sub.add_parser("remove", help="Remove a check entry from checks.json")
    p_crm.add_argument("check_id", help="Check ID to remove")

    p_cgi = chk_sub.add_parser("global-inputs", help="Inspect or update top-level global_inputs in checks.json")
    p_cgi.add_argument("--set", dest="set_paths", nargs="+", default=None)
    p_cgi.add_argument("--clear", action="store_true")

    p_run = sub.add_parser("run-checks", help="Execute checks, write local receipts/logs, and report coverage")
    p_run.add_argument("--tier", choices=["work", "all"], default="work")
    p_run.add_argument("--check", dest="checks", nargs="+", default=None)
    p_run.add_argument("--affected", action="store_true")
    p_run.add_argument("--scope", nargs="+", default=None, help="Narrow accepted checks to scope ID(s) (A####, A####:R#, M####, K####)")
    p_run.add_argument("--match", default=None, help="Case-insensitive regex filter on check ID")
    p_run.add_argument("--base", default=None)
    p_run.add_argument("--force", action="store_true")

    p_acc = sub.add_parser("accept", help="Accept check bindings (and optional manual sign-off) after human approval")
    p_acc.add_argument("check_ids", nargs="+", metavar="<chk-id>")
    p_acc.add_argument("--manual", choices=["pass", "fail", "skipped"], default=None)
    p_acc.add_argument("--note", default=None)

    # issue / proposal close
    p_iss = sub.add_parser("issue", help="Atomic issue closure (archives from tracker/ to archive/)")
    iss_sub = p_iss.add_subparsers(dest="issue_cmd", metavar="<action>")
    p_iclose = iss_sub.add_parser("close", help="Close and archive an issue")
    p_iclose.add_argument("record_id", help="Issue ID (I####)")
    p_iclose.add_argument("--status", required=True, choices=["resolved", "wontfix"])
    p_iclose.add_argument("--resolution", required=True)
    p_iclose.add_argument("--spawned", nargs="+", default=None)

    p_prop = sub.add_parser("proposal", help="Atomic proposal closure (archives from tracker/ to archive/)")
    prop_sub = p_prop.add_subparsers(dest="proposal_cmd", metavar="<action>")
    p_pclose = prop_sub.add_parser("close", help="Close and archive a proposal")
    p_pclose.add_argument("record_id", help="Proposal ID (P####)")
    p_pclose.add_argument("--status", required=True, choices=["accepted", "deferred", "rejected"])
    p_pclose.add_argument("--resolution", required=True)
    p_pclose.add_argument("--spawned", nargs="+", default=None)

    sub.add_parser(
        "lint",
        help="Validate workspace schema, triggers (user-direct|I####|P####), links, pointers, and checks",
    )

    p_next = sub.add_parser(
        "next-id",
        help="Allocate next sequential ID across active and archived records (read-only)",
    )
    p_next.add_argument(
        "kind",
        choices=["A", "M", "K", "D", "I", "P", "S"],
        help="Entity prefix: A (Area), M (Module), K (Contract), D (Decision), I (Issue), P (Proposal), S (Roadmap stage)",
    )

    p_repair = sub.add_parser(
        "repair-id",
        help="Resolve a duplicate ID (preserve archived/mainline record; rename incoming <old-path> to <new-id> and list inbound refs)",
    )
    p_repair.add_argument("old_path", help="Repository-relative path to colliding file under .agents/atlas/")
    p_repair.add_argument("new_id", help="Fresh target ID (e.g. I0005)")

    p_guide = sub.add_parser(
        "guide",
        help="Print compact on-demand domain recipes and minimal copy-paste examples",
    )
    p_guide.add_argument(
        "topic",
        nargs="?",
        choices=list(TOPIC_SUMMARIES.keys()),
        help="Guide topic (omit to list all topics)",
    )

    return parser


_CHECK_FLAGS = {
    "--mode",
    "--tier",
    "--reqs",
    "--enforces",
    "--argv",
    "--check-files",
    "--requires",
    "--prompt",
    "--runbook",
    "--root",
    "-h",
    "--help",
}


def _extract_check_argv(raw_argv: list[str]) -> tuple[list[str], list[str] | None]:
    """Extract tokens after `--argv` for `atlas check add|set` so child flags (-m, -q, -c) pass through."""
    if "--argv" not in raw_argv:
        return raw_argv, None
    idx = raw_argv.index("--argv")
    extracted: list[str] = []
    j = idx + 1
    while j < len(raw_argv) and raw_argv[j] not in _CHECK_FLAGS:
        extracted.append(raw_argv[j])
        j += 1
    cleaned = raw_argv[:idx] + raw_argv[j:]
    return cleaned, extracted


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    extracted_argv: list[str] | None = None
    if len(raw_argv) >= 2 and "check" in raw_argv and ("add" in raw_argv or "set" in raw_argv):
        raw_argv, extracted_argv = _extract_check_argv(raw_argv)

    parser = build_parser()
    args = parser.parse_args(raw_argv)

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "guide":
        return cmd_guide(args.topic)

    if args.command == "init":
        root = (args.root or Path.cwd()).resolve()
        return cmd_init(
            root,
            language=args.language,
            with_skills=args.with_skills,
            vendor_cli=args.vendor_cli,
        )

    if args.command == "install-skills":
        root = (args.root or Path.cwd()).resolve()
        return cmd_install_skills(
            root,
            target_dir=args.target,
            vendor_cli=args.vendor_cli,
            uninstall=args.uninstall,
        )

    try:
        root = args.root.resolve() if args.root else find_workspace_root()
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.command == "status":
        return cmd_status(
            root,
            show_issues=args.issues,
            show_failing=args.failing,
            show_stale=args.stale,
            show_unverified=args.unverified,
            scope_ids=args.scope,
            match_pattern=args.match,
        )
    if args.command == "find":
        return cmd_find(
            root,
            " ".join(args.query),
            domains=args.domain,
            use_regex=args.regex,
            show_all=args.show_all,
        )
    if args.command == "show":
        return cmd_show(root, args.targets, summary=args.summary, match_pattern=args.match)
    if args.command == "log":
        return cmd_log(
            root,
            args.check_id,
            match_pattern=args.match,
            context=args.context,
            max_matches=args.max_matches,
            count_only=args.count,
            tail=args.tail,
            head=args.head,
            lines_range=args.lines_range,
        )
    if args.command == "affected":
        return cmd_affected(
            root,
            paths_arg=args.paths,
            base_rev=args.base,
            scope_ids=args.scope,
            depth=args.depth,
            summary=args.summary,
            details=args.details,
        )
    if args.command == "check":
        if args.check_cmd == "add":
            return cmd_check_add(
                root,
                check_id=args.check_id,
                mode=args.mode,
                tier=args.tier,
                reqs=args.reqs,
                enforces=args.enforces,
                argv=extracted_argv if extracted_argv is not None else args.argv,
                check_files=args.check_files,
                requires=args.requires,
                prompt=args.prompt,
                runbook=args.runbook,
            )
        if args.check_cmd == "set":
            return cmd_check_set(
                root,
                check_id=args.check_id,
                tier=args.tier,
                reqs=args.reqs,
                enforces=args.enforces,
                argv=extracted_argv if extracted_argv is not None else args.argv,
                check_files=args.check_files,
                requires=args.requires,
                prompt=args.prompt,
                runbook=args.runbook,
            )
        if args.check_cmd == "remove":
            return cmd_check_remove(root, args.check_id)
        if args.check_cmd == "global-inputs":
            return cmd_check_global_inputs(root, args.set_paths, args.clear)
        parser.parse_args(["check", "--help"])
        return 1
    if args.command == "run-checks":
        return cmd_run_checks(
            root,
            tier=args.tier,
            explicit_checks=args.checks,
            affected=args.affected,
            scope_ids=args.scope,
            match_pattern=args.match,
            base_rev=args.base,
            force=args.force,
        )
    if args.command == "accept":
        return cmd_accept(root, check_ids=args.check_ids, manual_status=args.manual, note=args.note)
    if args.command == "issue":
        if args.issue_cmd == "close":
            return cmd_tracker_close(
                root,
                kind="issue",
                record_id=args.record_id,
                status=args.status,
                resolution=args.resolution,
                spawned=args.spawned,
            )
        parser.parse_args(["issue", "--help"])
        return 1
    if args.command == "proposal":
        if args.proposal_cmd == "close":
            return cmd_tracker_close(
                root,
                kind="proposal",
                record_id=args.record_id,
                status=args.status,
                resolution=args.resolution,
                spawned=args.spawned,
            )
        parser.parse_args(["proposal", "--help"])
        return 1
    if args.command == "lint":
        return cmd_lint(root)
    if args.command == "next-id":
        return cmd_next_id(root, args.kind)
    if args.command == "repair-id":
        return cmd_repair_id(root, args.old_path, args.new_id)

    parser.print_help()
    return 1
