"""Lantern Rotation (Dec 22): a deterministic hourly-bar paper bot.

Every three bars the bot ranks the seven Solana symbols by a blend of
4-hour and 10-hour log-momentum, penalised by recent hourly volatility,
and holds the best four names that clear a small positive hurdle at
about a fifth of equity each.  Cash is the default position: when no
name clears the hurdle the bot simply waits, which is what kept earlier
variants of this family near flat while buy-and-hold fell hard on the
published dev windows.  A holding leaves when its score fades below a
small negative band (a touch of hysteresis, so borderline names are not
churned) or when it trades 6% under its cost.  If the window is nearly
over and too few trades have happened to satisfy the activity guardrail,
one modest position in the strongest name is taken instead of sitting
out.  The bot reads no clock, environment or randomness, so the same
bars always yield the same orders.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Frozen strategy constants, chosen from the dev-window behaviour of this
# bot family (momentum ranking, volatility penalty, cash default).
REBALANCE_EVERY = 3        # bars between rotation checks (hourly bars)
TOP_N = 4                  # names held at once
WEIGHT = 0.20              # target equity fraction per name (cap 0.25)
ENTRY_HURDLE = 0.007       # minimum score to open a position
EXIT_BAND = -0.002         # sell when score falls to/below this
VOL_PENALTY = 1.8          # score -= VOL_PENALTY * hourly volatility
STOP_LOSS = 0.94           # sell below 94% of cost
SLIPPAGE_BPS = 800         # generous bound for fast hourly bars
MIN_NOTIONAL = 1_000_000   # 1 USDC in quote units
GUARDRAIL_MIN_TRADES = 8   # trades needed to stay eligible
GUARDRAIL_START_SEQ = 40   # bar from which the fallback may fire
GUARDRAIL_WEIGHT = 0.10    # modest fallback position size
CASH_HEAVY_RATIO = 0.35    # refill promptly above this cash fraction
MAX_ORDERS_PER_BATCH = 16  # hard cap on orders returned per batch

closes = {}                # symbol -> list of close prices (scaled ints)
orders_sent = 0            # rough trade counter for the guardrail


def log_return(series, back):
    """Log return over the last `back` bars, None without enough history."""
    if len(series) <= back or series[-1 - back] <= 0 or series[-1] <= 0:
        return None
    return math.log(series[-1] / series[-1 - back])


def hourly_volatility(series, window=24):
    """Standard deviation of the last `window` hourly log returns."""
    tail = series[-(window + 1):]
    rets = [math.log(cur / prev) for prev, cur in zip(tail, tail[1:])
            if prev > 0 and cur > 0]
    if len(rets) < 8:
        return None
    mean = sum(rets) / len(rets)
    return math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets))


def score(symbol):
    """Blended 4h/10h momentum minus volatility penalty, or None."""
    series = closes.get(symbol, [])
    fast = log_return(series, 4)
    slow = log_return(series, 10)
    vol = hourly_volatility(series)
    if fast is None or slow is None or vol is None:
        return None
    return 0.6 * fast + 0.4 * slow - VOL_PENALTY * vol


def ranked(state):
    """All scorable symbols, best first; name breaks ties deterministically."""
    board = []
    for symbol in sorted(state.symbols):
        value = score(symbol)
        if value is not None:
            board.append((value, symbol))
    board.sort(key=lambda item: (-item[0], item[1]))
    return board


def sell_order(state, symbol):
    holding = state.positions.get(symbol)
    if holding is None or holding.qty <= 0:
        return None
    return {"side": "sell", "symbol": symbol, "qty": holding.qty,
            "max_slippage_bps": SLIPPAGE_BPS}


def buy_order(state, symbol, fraction):
    """Buy `fraction` of equity, bounded by cash and the weight cap room."""
    budget = min(int(state.equity * fraction), state.cash,
                 state.weight_room(symbol))
    if budget < MIN_NOTIONAL:
        return None
    return {"side": "buy", "symbol": symbol,
            "notional_quote_units": budget, "max_slippage_bps": SLIPPAGE_BPS}


def on_batch(state, batch):
    global orders_sent
    for bar in batch["bars"]:
        closes.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []

    trading_seq = state.seq - state.warmup_bars
    orders = []

    # Stop-loss is checked every bar, rotation or not.
    stopped = set()
    for symbol in sorted(state.positions):
        holding = state.positions[symbol]
        if holding.cost > 0 and state.value(symbol, holding.qty) < holding.cost * STOP_LOSS:
            order = sell_order(state, symbol)
            if order:
                orders.append(order)
                stopped.add(symbol)

    board = ranked(state)
    scores = {symbol: value for value, symbol in board}
    targets = [symbol for value, symbol in board[:TOP_N] if value > ENTRY_HURDLE]

    rotation_bar = trading_seq % REBALANCE_EVERY == 0
    # Sell proceeds land next bar; if cash is heavy and a target is still
    # unheld, refill now instead of waiting for the next rotation.
    cash_heavy = state.cash > state.equity * CASH_HEAVY_RATIO and any(
        symbol not in state.positions for symbol in targets)

    if rotation_bar or cash_heavy:
        for symbol in sorted(state.positions):
            if symbol in stopped:
                continue
            if symbol not in targets and scores.get(symbol, 0.0) <= EXIT_BAND:
                order = sell_order(state, symbol)
                if order:
                    orders.append(order)
        spent = 0
        for symbol in targets:
            if symbol in state.positions or symbol in stopped:
                continue
            order = buy_order(state, symbol, WEIGHT)
            if order and spent + order["notional_quote_units"] <= state.cash:
                orders.append(order)
                spent += order["notional_quote_units"]

    # Guardrail fallback: never sit out the whole window.  Late on, if
    # too few trades have happened, take one modest position in the
    # strongest name so the entry stays eligible.
    if (trading_seq >= GUARDRAIL_START_SEQ
            and orders_sent + len(orders) < GUARDRAIL_MIN_TRADES and board):
        best = board[0][1]
        if best not in state.positions and not orders:
            order = buy_order(state, best, GUARDRAIL_WEIGHT)
            if order:
                orders.append(order)

    orders_sent += len(orders)
    return orders[:MAX_ORDERS_PER_BATCH]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
