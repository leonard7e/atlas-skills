"""Argument parsing and command dispatch for the unified `atlas` CLI."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from atlas_cli import __version__
from atlas_cli.commands_core import cmd_init, cmd_lint, cmd_next_id, cmd_repair_id
from atlas_cli.commands_read import cmd_affected, cmd_find, cmd_show, cmd_status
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

    p_status = sub.add_parser(
        "status",
        help="Compact workspace summary with active roadmap stage, counts, and lossless risk IDs",
    )
    p_status.add_argument("--summary", action="store_true", help="Compact summary (default)")
    p_status.add_argument("--issues", action="store_true", help="List active issues and open proposals")
    p_status.add_argument("--failing", action="store_true", help="List failing requirements and checks")
    p_status.add_argument("--stale", action="store_true", help="List stale requirements and checks")
    p_status.add_argument("--unverified", action="store_true", help="List unverified, observed, and bound requirements")

    p_find = sub.add_parser(
        "find",
        help="Case-insensitive tokenized AND search across active records and superseded decision tombstones",
    )
    p_find.add_argument("query", nargs="+", help="Search terms")

    p_show = sub.add_parser(
        "show",
        help="Show full record(s) with file path/line ranges, neighbors, coverage, or live check status",
    )
    p_show.add_argument("targets", nargs="+", metavar="<id|topic>", help="Entity ID(s), chk-<slug>, or Knowledge topic(s)")
    p_show.add_argument("--summary", action="store_true", help="Omit requirement bodies when showing an area")

    p_aff = sub.add_parser(
        "affected",
        help="Analyze touched modules, downstream impact, drift markers, and --scope violations",
    )
    p_aff.add_argument("--paths", nargs="+", default=None, help="Explicit paths or 'changed' (default: changed)")
    p_aff.add_argument("--base", default=None, help="Base VCS revision for merge-base diff + working tree")
    p_aff.add_argument("--scope", nargs="+", default=None, help="Allowed scope IDs (M####, K####, A####, A####:R#)")
    p_aff.add_argument("--depth", type=int, default=1, help="Downstream depends-on display depth (default: 1)")
    p_aff.add_argument("--summary", action="store_true", help="Omit file lists")
    p_aff.add_argument("--details", action="store_true", help="Enumerate all affected files without grouping")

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
        help="Resolve a duplicate ID by renaming <old-path> to <new-id> and listing inbound refs",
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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "guide":
        return cmd_guide(args.topic)

    if args.command == "init":
        root = (args.root or Path.cwd()).resolve()
        return cmd_init(root, language=args.language)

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
        )
    if args.command == "find":
        return cmd_find(root, " ".join(args.query))
    if args.command == "show":
        return cmd_show(root, args.targets, summary=args.summary)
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
    if args.command == "lint":
        return cmd_lint(root)
    if args.command == "next-id":
        return cmd_next_id(root, args.kind)
    if args.command == "repair-id":
        return cmd_repair_id(root, args.old_path, args.new_id)

    parser.print_help()
    return 1
