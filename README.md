[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Kikuk00/makefun-btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Kikuk00/makefun-btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
# BTC race bot — Donchian breakout with trailing stop

Trades cbBTC/USDC on 1-minute bars via the `agent-fun/bars-replay/v1`
protocol (hello once, one batch per minute, one reply per batch echoing
its seq). Python 3.13, standard library only, deterministic.

## Strategy

- **Entry:** the 1-minute close breaks above the highest close of the
  previous 120 bars (a 2-hour Donchian breakout). Full-size buy with all
  cash. A full-size round trip costs ~26–30 bps in fees, slippage and
  price impact, so entries wait for a real trend, not 1-minute noise
  (1-minute closes move ~7 bps std dev; many bars are flat).
- **Exit:** a trailing stop — sell everything when the close falls 100 bps
  (1%) below the highest close since entry. No take-profit; winners run
  while the trend lasts.
- **Fallback entry:** if no trade has filled by batch 720 (halfway), the
  breakout lookback shortens to 30 bars, so the bot still gets a trade in
  a flat or falling window (the race guardrail needs at least 1 trade).
- Orders name `max_slippage_bps` 200: far above any normal 1-minute move
  (max 52 bps on the dev window), but it caps the fill against a freak gap.

## Local dev grade

No docker in the build VM, so the grade was done with a scratch Python
replay simulator (`/tmp`, not shipped) implementing the harness's exact
integer fill math (fee 4 bps, slippage 2 bps, constant-product impact
against each bar's open depth, 1-bar latency, flatten at the last close),
driven by running the real `main.py` as a subprocess over the dev window,
plus a protocol smoke test (hello + batches via stdin).

Result on the dev window (1,440 bars): **net PnL +$36.78 USDC, 2 trades,
max drawdown 1.22%**. Robustness: the same rules earn $14–$37 across
lookbacks 90–240 bars and stops 80–150 bps, and the first half alone
earns +$30.65.

## Files

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — the kit's Python SDK shim, copied byte-for-byte
- `README.md` — this file
- `LICENSE` — MIT (written by `makefun init`)
- `.makefun/owner.json` — claim file naming the payout wallet

## Grade

```
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver docker
```
