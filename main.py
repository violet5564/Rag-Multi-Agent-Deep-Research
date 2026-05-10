import sys

from src.runtime.research_runner import DEFAULT_QUERY, format_run_summary, run_research


def main():
    user_query = " ".join(sys.argv[1:]).strip() or DEFAULT_QUERY
    final_state = run_research(user_query)
    print(f"Thread ID: {final_state['thread_id']}")
    print("")
    print(format_run_summary(final_state))


if __name__ == "__main__":
    main()
