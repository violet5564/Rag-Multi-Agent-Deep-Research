from __future__ import annotations

import argparse
import sys
from typing import Sequence
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def configure_output_encoding() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Phase 2 PostgreSQL persistence smoke test helper.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a research job against a fixed thread_id.")
    run_parser.add_argument("--thread-id", required=True, help="Thread id to reuse across runs.")
    run_parser.add_argument(
        "query",
        nargs="*",
        help="Optional research query. Defaults to the project prompt if omitted.",
    )

    check_parser = subparsers.add_parser("check", help="List stored checkpoints for a thread_id.")
    check_parser.add_argument("--thread-id", required=True, help="Thread id to inspect.")
    check_parser.add_argument("--limit", type=int, default=20, help="Maximum checkpoints to show.")

    return parser.parse_args()


def _format_checkpoint(item: dict[str, object], index: int) -> str:
    metadata = item.get("metadata", {})
    config = item.get("config", {})
    parent_config = item.get("parent_config", {})
    return (
        f"{index}. config={config}\n"
        f"   parent_config={parent_config}\n"
        f"   metadata={metadata}"
    )


def run_command(thread_id: str, query_parts: Sequence[str]) -> None:
    from src.runtime.checkpointing import list_thread_checkpoints
    from src.runtime.research_runner import DEFAULT_QUERY, format_run_summary, run_research

    query = " ".join(query_parts).strip() or DEFAULT_QUERY
    final_state = run_research(query, thread_id=thread_id)
    print(f"Thread ID: {final_state['thread_id']}")
    print(f"Run ID: {final_state['run_id']}")
    print("")
    print(format_run_summary(final_state))
    print("")
    checkpoints = list_thread_checkpoints(final_state["thread_id"])
    print(f"Checkpoint count: {len(checkpoints)}")
    for index, checkpoint in enumerate(checkpoints[:5], start=1):
        print(_format_checkpoint(checkpoint, index))


def check_command(thread_id: str, limit: int) -> None:
    from src.runtime.checkpointing import list_thread_checkpoints

    checkpoints = list_thread_checkpoints(thread_id, limit=limit)
    print(f"Thread ID: {thread_id}")
    print(f"Checkpoint count: {len(checkpoints)}")
    for index, checkpoint in enumerate(checkpoints, start=1):
        print(_format_checkpoint(checkpoint, index))


def main() -> None:
    configure_output_encoding()

    args = parse_args()
    if args.command == "run":
        run_command(args.thread_id, args.query)
        return
    if args.command == "check":
        check_command(args.thread_id, args.limit)
        return
    raise ValueError(f"Unsupported command: {args.command}")


if __name__ == "__main__":
    main()
