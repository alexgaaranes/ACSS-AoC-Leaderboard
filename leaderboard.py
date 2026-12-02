#!/usr/bin/env python3
"""Fetch an Advent of Code private leaderboard and keep one Discord message updated with it.

Configuration (environment variables):
  AOC_SESSION          AoC `session` cookie (required unless --input is used)
  AOC_LEADERBOARD_ID   private leaderboard ID (required unless --input is used)
  AOC_YEAR             event year (default: current year in December, otherwise last year)
  AOC_JOIN_CODE        private leaderboard invite code to show in the message (optional)
  AOC_USER_AGENT       contact info sent to AoC, as its maintainer asks of automated tools
  DISCORD_WEBHOOK_URL  Discord channel webhook URL (required unless --dry-run)
  DISCORD_MESSAGE_ID   message to edit; if empty, a new message is posted and its ID printed

Usage:
  python3 leaderboard.py                          # fetch and update Discord
  python3 leaderboard.py --dry-run                # fetch and print, don't touch Discord
  python3 leaderboard.py --input sample.json --dry-run
"""

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_USER_AGENT = "github.com/alexgaaranes/ACSS-AoC-Leaderboard by aaaranes@up.edu.ph"
DISCORD_USER_AGENT = "DiscordBot (https://github.com/alexgaaranes/ACSS-AoC-Leaderboard, 1.0)"
EMBED_DESCRIPTION_LIMIT = 4096
EMBED_COLOR = 0xFFFF66  # AoC gold
NAME_WIDTH = 20


def default_year():
    now = dt.datetime.now(dt.timezone.utc)
    return now.year if now.month == 12 else now.year - 1


def fetch_leaderboard(year, leaderboard_id, session, user_agent):
    url = f"https://adventofcode.com/{year}/leaderboard/private/view/{leaderboard_id}.json"
    req = urllib.request.Request(url, headers={
        "Cookie": f"session={session}",
        "User-Agent": user_agent,
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read().decode()
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        # AoC answers with an HTML page instead of JSON when the cookie is invalid or expired.
        sys.exit("AoC did not return JSON: the session cookie is probably expired, "
                 "or you are not a member of this leaderboard.")


def member_name(member):
    return member.get("name") or f"(anonymous #{member['id']})"


def day_stars(member, day):
    levels = member.get("completion_day_level", {}).get(str(day), {})
    return len(levels)


def render(data, join_code=None):
    members = list(data["members"].values())
    members.sort(key=lambda m: (-m.get("local_score", 0), -m.get("stars", 0),
                                m.get("last_star_ts") or float("inf")))

    days = max((int(d) for m in members for d in m.get("completion_day_level", {})), default=0)
    star_chars = {0: "·", 1: "☆", 2: "★"}

    header = f"{'#':>3} {'Name':<{NAME_WIDTH}} {'Pts':>5} {'★':>3}"
    if days:
        header += " " + "".join(str(d % 10) for d in range(1, days + 1))

    lines = []
    for rank, m in enumerate(members, start=1):
        name = member_name(m)
        if len(name) > NAME_WIDTH:
            name = name[:NAME_WIDTH - 1] + "…"
        line = f"{rank:>3} {name:<{NAME_WIDTH}} {m.get('local_score', 0):>5} {m.get('stars', 0):>3}"
        if days:
            line += " " + "".join(star_chars[day_stars(m, d)] for d in range(1, days + 1))
        lines.append(line)

    footer = f"Updated <t:{int(dt.datetime.now(dt.timezone.utc).timestamp())}:R> · ★ both parts · ☆ part 1"
    if join_code:
        footer = (f"**Join:** enter `{join_code}` at "
                  f"https://adventofcode.com/{data.get('event', '')}/leaderboard/private\n{footer}")

    def build(shown):
        body = "\n".join([header] + lines[:shown])
        if shown < len(lines):
            body += f"\n… and {len(lines) - shown} more"
        return f"```\n{body}\n```\n{footer}"

    shown = len(lines)
    description = build(shown)
    while len(description) > EMBED_DESCRIPTION_LIMIT and shown > 0:
        shown -= 1
        description = build(shown)

    if not members:
        description = f"No one has joined yet.\n{footer}"

    return {
        "title": f"🎄 Advent of Code {data.get('event', '')} Leaderboard",
        "description": description,
        "color": EMBED_COLOR,
    }


def discord_request(method, url, payload):
    req = urllib.request.Request(url, method=method, data=json.dumps(payload).encode(), headers={
        "Content-Type": "application/json",
        "User-Agent": DISCORD_USER_AGENT,
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode() or "null")


def publish(webhook_url, message_id, embed):
    payload = {"embeds": [embed], "allowed_mentions": {"parse": []}}
    webhook_url = webhook_url.rstrip("/")

    if message_id:
        try:
            discord_request("PATCH", f"{webhook_url}/messages/{message_id}", payload)
            print(f"Edited Discord message {message_id}.")
            return
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            print(f"Message {message_id} no longer exists; posting a new one.", file=sys.stderr)

    message = discord_request("POST", f"{webhook_url}?wait=true", payload)
    print(f"Posted new Discord message. Set DISCORD_MESSAGE_ID={message['id']} so later runs edit it.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", help="read leaderboard JSON from this file instead of fetching it")
    parser.add_argument("--dry-run", action="store_true", help="print the embed instead of sending it")
    args = parser.parse_args()

    env = os.environ.get
    if args.input:
        with open(args.input) as f:
            data = json.load(f)
    else:
        session, leaderboard_id = env("AOC_SESSION"), env("AOC_LEADERBOARD_ID")
        if not session or not leaderboard_id:
            sys.exit("AOC_SESSION and AOC_LEADERBOARD_ID must be set.")
        data = fetch_leaderboard(env("AOC_YEAR") or default_year(), leaderboard_id, session,
                                 env("AOC_USER_AGENT") or DEFAULT_USER_AGENT)

    embed = render(data, env("AOC_JOIN_CODE"))

    if args.dry_run:
        print(embed["title"])
        print(embed["description"])
        return

    webhook_url = env("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        sys.exit("DISCORD_WEBHOOK_URL must be set.")
    publish(webhook_url, env("DISCORD_MESSAGE_ID"), embed)


if __name__ == "__main__":
    main()
