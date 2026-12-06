# nba-props-backtest

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/sports-data-hq/nba-props-backtest/blob/main/props_backtest.ipynb)

Check NBA player props against the closing line, using real sportsbook history since 2023. Three modes, one script:

- **player:** every closing line for one player and market beside what he actually recorded, his over rate against the price, and what happened when the line moved.
- **movement:** split a player's games by how the line moved from open to close, see what followed, and trace the biggest moves book by book before tip-off.
- **idea:** test a league-wide angle ("points overs for road underdogs") in one call, with the sample size, a 95% interval, and the market's implied and margin-free probability.

```bash
pip install -r requirements.txt
export DUNKAPI_API_KEY=your_key      # free: https://dunkapi.com/signup (500 credits a month)

python props_backtest.py player "Jalen Brunson" --market player_points --since 2025-10-01
python props_backtest.py idea --market player_points --side over --home-away away --role underdog --since 2024-10-01
python props_backtest.py movement "Jalen Brunson" --market player_points --since 2025-10-01 --trace 1
```

Example output (Dec 5 2026):

```
Jalen Brunson player_points, 116 graded games since 2025-10-01
  over rate 48.3% vs 53.3% implied by the over price
  average line 26.8, average actual 26.3, mean margin -0.5

points overs, filters {'league': 'nba', 'from_date': '2024-10-01', 'home_away': 'away', 'team_role': 'underdog'}
  13,329 results across 1,762 games and 538 players
  hit rate 48.6% (95% interval 47.8% to 49.5%)
  market implied 53.1%, fair (margin removed) 49.8%
```

Movement mode, same player:

```
Jalen Brunson player_points, 116 graded games since 2025-10-01: opening vs closing line
              games  avg move  over at close  over the open  actual - close
  moved down     38      -1.2          47.4%          42.1%            -0.1
  flat           54      +0.0          44.4%          44.4%            -1.5
  moved up       24      +1.2          58.3%          70.8%            +1.2
  Small samples: one player's season says little on its own. Use idea mode for league-wide tests.

  2026-02-06: open 26.5 -> close 29.5, scored 12 (under)
    betmgm         26.5 at T-589m  ->   29.5 at T+6m    (+3)
    betonlineag    27.5 at T-589m  ->   29.5 at T+6m    (+2)
    bovada         26.5 at T-589m  ->   29.5 at T+6m    (+3)
    draftkings     27.5 at T-589m  ->   29.5 at T+6m    (+2)
    espnbet        26.5 at T-589m  ->   29.5 at T+6m    (+3)
    fanduel        26.5 at T-589m  ->   29.5 at T+6m    (+3)
    pinnacle       26.5 at T-589m  ->   29.5 at T+6m    (+3)
```

## The data

[DunkAPI](https://dunkapi.com/data/player-props?utm_source=github&utm_medium=readme&utm_campaign=nba-props-backtest) holds NBA prop lines by sportsbook from May 2023: points, rebounds, assists, threes, the combos, blocks, steals, and double- and triple-doubles, with the closing line and the opening line where held. `get_prop_history` grades each closing line against the box score; `get_prop_backtest` runs the aggregate. WNBA and men's college props work the same way with `league="wnba"` or `"ncaam"`.

Credits: a player search costs 1, history 10 for every 25 games played, a backtest 25, and each movement trace 10. Everything above fits in the free 500 a month.

## Ideas to extend it

- Loop over a roster and rank players by margin against the closing line.
- Join to `get_player_games` for minutes and usage, and model the line yourself.
- Run movement mode across a roster to see whether moves toward the over held up beyond one player.

This is a research tool. A past hit rate describes a sample; it is not a pick.

Uses the [dunkapi](https://pypi.org/project/dunkapi/) Python client (no dependencies). DunkAPI is also a hosted MCP server for Claude, ChatGPT and Cursor: https://dunkapi.com/mcp?utm_source=github&utm_medium=readme&utm_campaign=nba-props-backtest

MIT licensed.
