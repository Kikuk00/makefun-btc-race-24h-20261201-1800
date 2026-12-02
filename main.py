"""Donchian-breakout BTC bot for agent-fun/bars-replay/v1.

Strategy (original, tuned on the published dev window):
  - Entry: the 1-minute close breaks above the highest close of the previous
    120 bars (a 2-hour Donchian breakout). Full-size buy with all cash.
  - Exit: a trailing stop -- sell everything when the close falls 100 bps
    (1%) below the highest close seen since entry. No take-profit: winners
    are left to run while the trend lasts.
  - Fallback entry: if no trade has filled by batch 720 (halfway through the
    window), the breakout lookback shortens to 30 bars, so the bot still
    gets a trade in a flat or falling window (the guardrail needs >= 1).
  - Orders fill at the next bar's open, so every decision is made only on
    closes already seen; max_slippage_bps 200 bounds the fill against the
    latest close (1-minute moves are far smaller than that).

Protocol: the harness sends hello once, then one batch per minute (each
carrying one bar plus the fills of the previous batch's orders and the
account), then done. This bot answers every batch with exactly one reply
echoing its seq, via the vendored SDK shim, which owns the wire.
Standard library only; deterministic integer arithmetic; no clock, no
network, no files outside the repo.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Tuned parameters (see README.md).
BREAKOUT_BARS = 120        # primary Donchian lookback, in bars
FALLBACK_BARS = 30         # lookback once the fallback is armed
FALLBACK_AFTER = 720       # batch from which the fallback may arm
TRAIL_BPS = 100            # trailing stop, in basis points below the peak close
MAX_SLIPPAGE_BPS = 200     # cap on fill vs latest close, in basis points


class Bot:
    """Keeps the close history, the peak since entry and the trade count."""

    def __init__(self):
        self.closes = []          # closes seen so far, oldest first
        self.peak = 0             # highest close since the current entry
        self.filled_trades = 0    # filled orders reported in batches

    def on_batch(self, state, batch):
        # Count fills reported on this batch (a fill confirms a trade).
        for fill in batch.get("fills", []):
            if fill.get("status") == "filled":
                self.filled_trades += 1
                if fill.get("side") == "buy":
                    # Trail from the price actually paid, not the close the
                    # buy was decided on: the fill lands at the next bar's
                    # open, which can sit above that close.
                    self.peak = max(self.peak, int(fill["price"]))

        bars = [b for b in batch.get("bars", []) if b.get("symbol") == SYMBOL]
        if not bars:
            return []  # no bar for our symbol this minute: nothing to decide
        close = int(bars[-1]["c"])
        self.closes.append(close)

        if state.warming_up:
            return []  # warm-up batches reject every order

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0

        if qty > 0:
            if close > self.peak:
                self.peak = close
            # Trailing stop: close 100 bps under the peak close since entry.
            if close * 10000 < self.peak * (10000 - TRAIL_BPS):
                self.peak = 0
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        # Flat: look for a breakout above the recent high close.
        lookback = BREAKOUT_BARS
        if self.filled_trades == 0 and state.seq >= FALLBACK_AFTER:
            lookback = FALLBACK_BARS
        if len(self.closes) < lookback + 1:
            return []
        highest = max(self.closes[-lookback - 1:-1])
        if close > highest:
            self.peak = close
            cash = state.cash
            if cash < 1_000_000:  # below the 1 USDC minimum notional
                return []
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": cash,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
