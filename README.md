# Lantern Rotation (Dec 22)

[![make.fun competition](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)
[![rank](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/dongcidaci111/makefun-sol-dec22b/rank.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)
[![reward](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/dongcidaci111/makefun-sol-dec22b/reward.svg)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-hourly-solana-trading-c7512e04)

A deterministic paper-trading bot for the make.fun bounty
[Hourly Solana Trading Bot Challenge (Dec 22)](https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04).

Every three bars it ranks the seven symbols by blended 4h/10h
log-momentum minus 1.8x recent hourly volatility, holds the best four
names clearing a small positive hurdle at about 20% of equity each, and
otherwise stays in cash. Holdings are sold when their score fades below
a small negative band or they fall 6% below cost; a late fallback
position keeps the entry above the minimum-trade guardrail. No clock,
environment or randomness is read, so identical bars always produce
identical orders.

Run it (it speaks the bars-replay/v1 line protocol on stdin/stdout):

```sh
python3 main.py
```
