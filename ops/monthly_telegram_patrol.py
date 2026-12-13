"""Check the latest DOSM indices and send a Telegram report."""

import json
import os
from datetime import date
from http.client import HTTPException
from math import isfinite
from urllib.error import HTTPError
from urllib.request import Request, urlopen

APIFY_URL = (
    "https://api.apify.com/v2/actors/lingfong~me-material-cost-intelligence/"
    "run-sync-get-dataset-items?format=json"
)
ACTOR_INPUT = {
    "run_mode": "latest",
    "geography": "all",
    "items": [],
    "include_metrics": True,
    "detect_revisions": True,
    "snapshotStoreName": "me-material-cost-canary",
}


def post_json(url, payload, *, timeout, headers=None):
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def report_lines(rows):
    latest_month = max(date.fromisoformat(row["date"]) for row in rows).strftime("%Y-%m")
    revisions = [row for row in rows if row.get("revision_detected") is True]
    movers = [
        row for row in rows
        if row["date"][:7] == latest_month
        and type(row.get("mom_change_pct")) in (int, float)
        and isfinite(row["mom_change_pct"])
    ]
    movers.sort(key=lambda row: (-abs(row["mom_change_pct"]), row["item"], row["region"]))

    lines = [
        "DOSM M&E monthly patrol",
        f"Latest data month: {latest_month}",
        f"Records returned: {len(rows)}",
        f"Revisions detected: {len(revisions)}",
        "",
        "Top 3 equipment categories by absolute MoM change",
    ]
    ranked_items = set()
    for row in movers:
        if row["item"] in ranked_items:
            continue
        ranked_items.add(row["item"])
        lines.append(f"{len(ranked_items)}. {row['item_label']} ({row['region']}) {row['mom_change_pct']:+.2f}%")
        if len(ranked_items) == 3:
            break
    if not ranked_items:
        lines.append("No comparable MoM values for the latest data month.")

    if revisions:
        lines.extend(("", "Revision details (previous → current index)"))
        for row in revisions:
            lines.append(
                f"• {row['date'][:7]} {row['item_label']} ({row['region']}) "
                f"{row['previous_published_value']} → {row['index_value']}"
            )
    return lines


def send_report(lines, token, chat_id, apify_token):
    message = ""
    for line in lines:
        for secret in (token, apify_token):
            if secret:
                line = line.replace(secret, "[redacted]")
        # Leave space for UTF-16 characters and split long reports between entries.
        line = line[:1700]
        if len(message) + len(line) + 1 > 1800:
            send_message(message, token, chat_id)
            message = "DOSM M&E monthly patrol (continued)\n"
        message += line + "\n"
    send_message(message, token, chat_id)


def send_message(message, token, chat_id):
    result = post_json(
        f"https://api.telegram.org/bot{token}/sendMessage",
        {"chat_id": chat_id, "text": message.rstrip()},
        timeout=20,
    )
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise ValueError("Telegram did not acknowledge the message.")


def main():
    apify_token = os.getenv("APIFY_TOKEN")
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not telegram_token or not chat_id:
        print("Telegram configuration is missing. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.")
        return 1

    issue = None
    try:
        if not apify_token:
            issue = "APIFY_TOKEN is missing."
        else:
            rows = post_json(
                APIFY_URL, ACTOR_INPUT, timeout=310, headers={"Authorization": f"Bearer {apify_token}"}
            )
            if not isinstance(rows, list):
                issue = "Apify returned an invalid dataset response."
            elif not rows:
                issue = "Apify returned zero records."
            else:
                lines = report_lines(rows)
    except HTTPError as error:
        issue = f"Apify returned HTTP {error.code}."
    except (OSError, HTTPException, ValueError, TypeError, KeyError, OverflowError):
        issue = "Apify request failed or returned invalid records."

    if issue:
        lines = ["DOSM M&E monthly patrol alert", issue]
        print(issue)
    try:
        send_report(lines, telegram_token, chat_id, apify_token)
    except (OSError, HTTPException, ValueError):
        print("Telegram notification failed. Check Telegram credentials, chat access, and availability.")
        return 1
    if issue:
        return 1
    print("Telegram patrol report sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
