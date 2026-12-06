"""Backtest NBA player props against the closing line with DunkAPI.

    pip install -r requirements.txt
    export DUNKAPI_API_KEY=...       # free key: https://dunkapi.com/signup

    # One player: every closing line since a date beside what he scored.
    python props_backtest.py player "Jalen Brunson" --market player_points --since 2025-10-01

    # One idea across the whole league: points overs for road underdogs.
    python props_backtest.py idea --market player_points --side over --home-away away --role underdog --since 2024-10-01

    # How the line moved from open to close, and what followed. --trace shows the
    # biggest moves book by book (10 credits each).
    python props_backtest.py movement "Jalen Brunson" --market player_points --since 2025-10-01 --trace 2

Credits: search 1, history 10 for every 25 games played, one backtest 25, one
movement trace 10. All of it fits in the free 500 credits a month.
"""
import argparse

import pandas as pd
from dunkapi import Client


def implied(american):
    """American odds -> implied probability (with the book's margin in it)."""
    a = float(american)
    return 100 / (a + 100) if a > 0 else -a / (-a + 100)


def player_history(client, name, market, since):
    match = client.search_players(name, limit=1)["players"]
    if not match:
        raise SystemExit(f"No player found for {name!r}")
    player = match[0]
    rows, start = [], since
    while start:
        page = client.get_prop_history(player["player_id"], market, from_date=start, limit=200)
        rows += page["games"] if isinstance(page["games"], list) else page.get("history", [])
        start = page.get("next_from_date") if page.get("truncated") else None
    return player, pd.DataFrame(rows)


def run_player(client, args):
    player, df = player_history(client, args.name, args.market, args.since)
    if df.empty:
        raise SystemExit("No graded lines in that range.")
    graded = df[df["result"].isin(["over", "under"])].copy()
    graded["over_implied"] = graded["over_odds"].map(implied)
    print(f"{player['name']} {args.market}, {len(graded)} graded games since {args.since}")
    print(f"  over rate {(graded['result'] == 'over').mean():.1%} vs {graded['over_implied'].mean():.1%} implied by the over price")
    print(f"  average line {graded['line'].mean():.1f}, average actual {graded['actual'].mean():.1f}, mean margin {graded['margin'].mean():+.1f}")
    moved = graded[graded["open_line"].notna() & (graded["open_line"] != graded["line"])]
    if len(moved):
        up = moved[moved["line"] > moved["open_line"]]
        print(f"  line moved open to close in {len(moved)} games; when it moved up the over hit {(up['result'] == 'over').mean():.1%} of {len(up)}")
    print(graded[["game_date", "open_line", "line", "actual", "result"]].tail(10).to_string(index=False))


def run_idea(client, args):
    # client.call reaches any tool by name, so this works on every client version.
    params = {"market": args.market, "side": args.side, "home_away": args.home_away,
              "team_role": args.role, "from_date": args.since}
    r = client.call("get_prop_backtest", {k: v for k, v in params.items() if v is not None})
    lo, hi = r["hit_rate_interval_95"]
    print(f"{r['label']} {r['side']}s, filters {r['filters']}")
    print(f"  {r['results']:,} results across {r['games']:,} games and {r['players']:,} players")
    print(f"  hit rate {r['hit_rate']:.1%} (95% interval {lo:.1%} to {hi:.1%})")
    print(f"  market implied {r['avg_implied_prob']:.1%}, fair (margin removed) {r['avg_fair_prob']:.1%}")
    print("  by season:")
    for s in r["by_season"]:
        print(f"    {s['season'] - 1}-{str(s['season'])[2:]}: {s['hit_rate']:.1%} of {s['results']:,} (fair {s['avg_fair_prob']:.1%})")
    print("  A past hit rate is a description of the sample, not a forecast.")


def tminus(minutes):
    """Minutes before the scheduled start as T-90m; a capture after it (late tip) as T+6m."""
    return f"T-{minutes:.0f}m" if minutes >= 0 else f"T+{-minutes:.0f}m"


def run_movement(client, args):
    player, df = player_history(client, args.name, args.market, args.since)
    graded = df[df["result"].isin(["over", "under"]) & df["open_line"].notna()].copy()
    if graded.empty:
        raise SystemExit("No graded lines with an opening line in that range.")
    graded["move"] = graded["line"] - graded["open_line"]
    graded["bucket"] = pd.cut(graded["move"], [-99, -0.5, 0.49, 99], labels=["moved down", "flat", "moved up"])
    print(f"{player['name']} {args.market}, {len(graded)} graded games since {args.since}: opening vs closing line")
    print(f"  {'':<11}{'games':>6}{'avg move':>10}{'over at close':>15}{'over the open':>15}{'actual - close':>16}")
    for name, g in graded.groupby("bucket", observed=True):
        print(f"  {name:<11}{len(g):>6}{g['move'].mean():>+10.1f}{(g['result'] == 'over').mean():>15.1%}"
              f"{(g['actual'] > g['open_line']).mean():>15.1%}{(g['actual'] - g['line']).mean():>+16.1f}")
    print("  Small samples: one player's season says little on its own. Use idea mode for league-wide tests.")
    for _, row in graded.reindex(graded["move"].abs().sort_values(ascending=False).index).head(args.trace).iterrows():
        m = client.call("get_prop_movement", {"game_id": row["game_id"], "player_id": player["player_id"], "market": args.market})
        print(f"\n  {row['game_date']}: open {row['open_line']} -> close {row['line']}, scored {row['actual']:.0f} ({row['result']})")
        for b in m["books"]:
            first, last = b["snapshots"][0], b["snapshots"][-1]
            print(f"    {b['bookmaker']:<13} {first['line']:>5} at {tminus(first['minutes_before_scheduled_start']):<7}"
                  f" ->  {last['line']:>5} at {tminus(last['minutes_before_scheduled_start']):<7} ({b['line_change']:+g})")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("player")
    p.add_argument("name")
    p.add_argument("--market", default="player_points")
    p.add_argument("--since", default="2025-10-01")
    i = sub.add_parser("idea")
    i.add_argument("--market", default="player_points")
    i.add_argument("--side", choices=["over", "under"], default="over")
    i.add_argument("--home-away", choices=["home", "away"])
    i.add_argument("--role", choices=["favorite", "underdog"])
    i.add_argument("--since", default="2024-10-01")
    m = sub.add_parser("movement")
    m.add_argument("name")
    m.add_argument("--market", default="player_points")
    m.add_argument("--since", default="2025-10-01")
    m.add_argument("--trace", type=int, default=0, help="book-by-book timeline for the N biggest moves (10 credits each)")
    args = ap.parse_args()

    client = Client()
    {"player": run_player, "idea": run_idea, "movement": run_movement}[args.mode](client, args)
    print("credits left:", client.last_credits_remaining)


if __name__ == "__main__":
    main()
