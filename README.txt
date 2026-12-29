JD SWING PRO V2 → TELEGRAM ONLINE RUNNER (prototype 0.1)

WHAT IT DOES
- Uses the current saved monitor's candidate Setup A + Continuation logic as a Python online runner.
- Checks closed 15-minute candles for the configured list: 7 major FX pairs, GBPJPY, XAUUSD, XAGUSD, NAS100.
- Automatically calculates 1H zones; no manual zone top/bottom entry.
- Sends Telegram messages with side, entry, SL, TP and R:R.
- GitHub Actions scheduled job is designed to run every 15 minutes; no phone/browser needs to stay open.
- Free public-repository GitHub Actions usage is the intended hosting route; market data API is public/no key.

IMPORTANT LIMITATIONS
- This is a prototype port of the current monitor's live signal checks, NOT a full TradingView Pine runtime or guaranteed candle-by-candle parity.
- The monitor itself has previously been identified as needing chart-by-chart parity validation. Verify each alert in TradingView before any trade.
- Data feed is Biquote MT5/CFD indicative pricing and may differ from TradingView/broker.
- NAS100 naming can differ by data provider. If its symbol is not found, edit NAS100_SYMBOL in workflow after checking provider catalogue.
- Runner defaults: 15M chart signals, 1H zone timeframe, wick/body 2, sweep lookback 12, continuation pivot 3, expiry 40, fallback 3R, 5 ticks buffer. Adjust only after user approves.

SETUP (PHONE FRIENDLY)
1. Create a GitHub account or open your existing one; create a PUBLIC repository named jd-swing-telegram-engine.
2. Upload the contents of this folder to the repository (runner.py, README.txt, .github/workflows/scan.yml).
3. In repository Settings → Secrets and variables → Actions → New repository secret, add:
   TELEGRAM_BOT_TOKEN = your newly rotated BotFather token
   TELEGRAM_CHAT_ID = the numeric ID you got from @userinfobot
   Never paste these secrets into chat, README, source code, or a public file.
4. Open Actions tab and enable workflows if GitHub asks.
5. Select “JD Swing Telegram Scanner” → Run workflow for a first manual run.
6. If it completes successfully, it will schedule scans every 15 minutes. Open the bot in Telegram and ensure you pressed Start.
7. If GitHub push fails, duplicate suppression will not persist between runs; fix repository write access before relying on alerts.

BOT TOKEN SAFETY
The first token was pasted into chat, so revoke it in BotFather and use only the new token in GitHub Secrets. Never share it.
