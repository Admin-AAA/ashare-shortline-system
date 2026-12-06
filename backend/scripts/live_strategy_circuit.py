import argparse
import json
from dataclasses import asdict
from datetime import date

from app.db.session import SessionLocal
from app.engine.trading_calendar import latest_allowed_bar_date
from app.services.daily_output_check import expected_short_strategies
from app.services.live_strategy_circuit import monthly_live_excess, negative_streak, paused_on, resume_strategy


def main() -> None:
    parser = argparse.ArgumentParser()
    subcommands = parser.add_subparsers(dest="command", required=True)
    show = subcommands.add_parser("show", help="查看实盘月度超额及已落库暂停状态")
    show.add_argument("--as-of", type=date.fromisoformat)
    resume = subcommands.add_parser("resume", help="人工恢复已熔断的策略")
    resume.add_argument("strategy_id")
    resume.add_argument("--reason", required=True)
    args = parser.parse_args()
    if args.command == "resume":
        print(resume_strategy(args.strategy_id, args.reason))
        return

    as_of = args.as_of or date.fromisoformat(latest_allowed_bar_date())
    with SessionLocal() as db:
        strategies = set(expected_short_strategies(db, as_of.isoformat()))
        reports = monthly_live_excess(db, strategies, as_of)
        paused = paused_on(db, strategies, as_of.isoformat())
    print(json.dumps({"as_of": as_of.isoformat(), "paused": sorted(paused), "strategies": {
        sid: {"months": [asdict(month) for month in reports[sid]],
              "latest_three_negative": bool(negative_streak(reports[sid]))}
        for sid in sorted(reports)
    }}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
