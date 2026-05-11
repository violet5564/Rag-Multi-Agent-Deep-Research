from __future__ import annotations

import argparse


def _print_check_result(result) -> int:
    status = "ok" if result.ok else "fail"
    print(f"{result.name}: {status} - {result.message}")
    return 0 if result.ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Lightweight runtime health checks.")
    parser.add_argument(
        "target",
        choices=["app", "postgres", "redis", "chroma", "config"],
        help="Health target to inspect.",
    )
    args = parser.parse_args()

    if args.target == "postgres":
        from src.runtime.health import check_postgres_health

        return _print_check_result(check_postgres_health())
    if args.target == "redis":
        from src.runtime.health import check_redis_health

        return _print_check_result(check_redis_health())
    if args.target == "chroma":
        from src.runtime.health import check_chroma_health

        return _print_check_result(check_chroma_health())
    if args.target == "config":
        from src.runtime.health import get_startup_warnings

        warnings = get_startup_warnings()
        if warnings:
            print("config: warn")
            for warning in warnings:
                print(f"- {warning}")
        else:
            print("config: ok")
        return 0

    from src.runtime.health import build_startup_health_report, format_startup_health_report

    report = build_startup_health_report()
    print(format_startup_health_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
