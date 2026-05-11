import argparse
import sys


def configure_output_encoding() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the LangGraph deep research pipeline.")
    parser.add_argument(
        "--thread-id",
        dest="thread_id",
        default=None,
        help="Reuse an existing research thread_id for PostgreSQL checkpoint persistence tests.",
    )
    parser.add_argument(
        "query",
        nargs="*",
        help="Optional research query. If omitted, the default report prompt is used.",
    )
    return parser.parse_args()


def main():
    configure_output_encoding()

    from src.runtime.research_runner import DEFAULT_QUERY, format_run_summary, run_research

    args = parse_args()
    user_query = " ".join(args.query).strip() or DEFAULT_QUERY
    final_state = run_research(user_query, thread_id=args.thread_id)
    print(f"Thread ID: {final_state['thread_id']}")
    print(f"Run ID: {final_state['run_id']}")
    print("")
    print(format_run_summary(final_state))


if __name__ == "__main__":
    main()
