# ACSS AoC Leaderboard

Keeps one Discord message up to date with our Advent of Code private leaderboard.
A GitHub Actions workflow runs `leaderboard.py` every 30 minutes in December; the script
fetches the leaderboard JSON from AoC and edits the message through a Discord webhook.

Ranking is by AoC local score, then stars, then who got their last star first.

## Setup

1. **Private leaderboard** — create one on adventofcode.com and have everyone join with the
   invite code. The leaderboard ID is the number in its URL — the part of the invite code
   before the dash (`4169070` for `4169070-a7697554`).
2. **AoC session cookie** — while logged in to adventofcode.com, open dev tools →
   Application/Storage → Cookies → copy the `session` value. It lasts about a month.
3. **Discord webhook** — channel settings → Integrations → Webhooks → New Webhook → Copy URL.
4. **Repository secrets** (Settings → Secrets and variables → Actions → *Secrets*):
   - `AOC_SESSION`
   - `AOC_LEADERBOARD_ID`
   - `DISCORD_WEBHOOK_URL`
5. **First run** — Actions → *Update AoC leaderboard* → *Run workflow*. With no message ID set,
   it posts a new message; the log prints `Set DISCORD_MESSAGE_ID=...`.
6. **Repository variable** (same page, *Variables* tab): `DISCORD_MESSAGE_ID` = that ID.
   From now on every run edits that message.

Optional variables:
- `AOC_JOIN_CODE` — invite code shown in the message so people can join (e.g. `4169070-a7697554`).
- `AOC_YEAR` — defaults to the current year in December.

## Local testing

```bash
python3 leaderboard.py --input sample.json --dry-run
```

With `AOC_SESSION` and `AOC_LEADERBOARD_ID` exported, `python3 leaderboard.py --dry-run`
fetches the real leaderboard and prints it without touching Discord.
