import hashlib
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

DASHBOARD_URL = os.getenv(
    "SPPU_DASHBOARD_URL",
    "https://onlineresults.unipune.ac.in/result/dashboard/default",
)
STATE_FILE = Path(os.getenv("STATE_FILE", "data/state.json"))
TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "25"))
USER_AGENT = "Mozilla/5.0 (compatible; SPPU-Result-Monitor/1.0)"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("sppu-monitor")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize(value: str) -> str:
    return " ".join((value or "").replace("\xa0", " ").split()).strip()


def stable_key(title: str, result_date: str, action_args: list[str]) -> str:
    # The result title/date and portal's action parameters identify a row.
    # Serial number is deliberately excluded because rows can be reordered.
    raw = "|".join([
        normalize(title).casefold(),
        normalize(result_date).casefold(),
        *(normalize(x).casefold() for x in action_args),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_action_args(onclick: str) -> list[str]:
    match = re.search(r"Enterdetails\s*\((.*)\)", onclick or "", re.I)
    if not match:
        return []
    # The portal currently passes quoted comma-separated arguments.
    return [
        normalize(x.strip().strip("'").strip('"'))
        for x in match.group(1).split(",")
    ]


def parse_dashboard(html: str) -> dict[str, dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    table_rows = soup.find_all("tr")
    results: dict[str, dict[str, Any]] = {}

    for row in table_rows:
        cells = row.find_all("td")
        if len(cells) < 3:
            continue

        anchor = row.find("a", onclick=True)
        if anchor is None:
            # Some versions render the action on an input/button.
            anchor = row.find(["input", "button"], onclick=True)
        if anchor is None:
            continue

        onclick = anchor.get("onclick", "")
        args = parse_action_args(onclick)
        if not args:
            continue

        serial = normalize(cells[0].get_text(" ", strip=True))
        title = normalize(cells[1].get_text(" ", strip=True))
        result_date = normalize(cells[2].get_text(" ", strip=True))

        if not title or not result_date:
            continue

        key = stable_key(title, result_date, args)
        results[key] = {
            "key": key,
            "serial_number": serial,
            "title": title,
            "result_date": result_date,
            "portal_action_args": args,
            "last_seen_at": utc_now(),
        }

    # A zero-row parse is treated as an invalid/changed page, never as deletion.
    if not results:
        raise RuntimeError(
            "No result rows were parsed. The portal may be unavailable or its HTML changed; "
            "refusing to interpret this as mass deletion."
        )
    return results


def fetch_results() -> dict[str, dict[str, Any]]:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    response = session.get(DASHBOARD_URL, timeout=TIMEOUT)
    response.raise_for_status()

    content_type = response.headers.get("Content-Type", "").lower()
    if "html" not in content_type and "<html" not in response.text[:1000].lower():
        raise RuntimeError(f"Unexpected dashboard response type: {content_type!r}")

    body = response.text
    lowered = body.lower()
    if any(marker in lowered for marker in [
        "access denied", "temporarily unavailable", "service unavailable",
        "captcha", "request blocked",
    ]) and len(body) < 100_000:
        raise RuntimeError("Portal returned a block/error page; no deletion check performed.")

    return parse_dashboard(body)


def load_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return {"initialized": False, "results": {}, "last_successful_check": None}

    with STATE_FILE.open("r", encoding="utf-8") as f:
        state = json.load(f)

    if not isinstance(state, dict) or not isinstance(state.get("results"), dict):
        raise RuntimeError("State file is invalid; refusing to overwrite monitoring history.")
    return state


def save_state(state: dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_path = STATE_FILE.with_suffix(".tmp")
    with temp_path.open("w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.write("\n")
    temp_path.replace(STATE_FILE)


def telegram_send(message: str) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID secrets are required.")

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    response = requests.post(
        url,
        json={"chat_id": chat_id, "text": message, "disable_web_page_preview": True},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram rejected notification: {payload}")


def removal_message(result: dict[str, Any], detected_at: str) -> str:
    return (
        "🚨 SPPU RESULT REMOVAL DETECTED\n\n"
        f"Course / Result: {result['title']}\n"
        f"Result date: {result['result_date']}\n"
        f"Last known serial no.: {result.get('serial_number') or 'Not available'}\n"
        f"Last seen: {result.get('last_seen_at') or 'Not available'}\n"
        f"Detected at (UTC): {detected_at}\n\n"
        "This entry was present in an earlier successful dashboard check "
        "but is missing from the latest successful check.\n"
        "Check the official portal to confirm:\n"
        f"{DASHBOARD_URL}"
    )


def run_once() -> str:
    log.info("Fetching SPPU dashboard: %s", DASHBOARD_URL)
    current = fetch_results()
    state = load_state()
    now = utc_now()

    if not state.get("initialized"):
        state["initialized"] = True
        state["results"] = current
        state["last_successful_check"] = now
        save_state(state)
        log.info("Initial baseline saved: %d result entries. No alerts sent.", len(current))
        return "baseline"

    previous = state["results"]
    removed_keys = set(previous) - set(current)

    # Confirm suspected removals with a second independent successful fetch.
    # This reduces false alarms caused by a transient partial dashboard response.
    if removed_keys:
        confirmation = fetch_results()
        confirmed_missing = set(previous) - set(confirmation)
        removed_keys &= confirmed_missing
        current = confirmation

    returned_keys = set(current) - set(previous)

    # Send first; only record the alert after Telegram confirms delivery.
    alerts_sent = 0
    for key in sorted(removed_keys):
        old = previous[key]
        if old.get("missing_alerted", False):
            continue
        telegram_send(removal_message(old, now))
        old["missing_alerted"] = True
        old["missing_detected_at"] = now
        alerts_sent += 1
        log.warning("Removal alert sent: %s", old.get("title"))

    # Current rows refresh last-seen timestamps. A row that reappears starts
    # a new monitoring cycle, so a later disappearance can alert again.
    merged: dict[str, dict[str, Any]] = {}
    for key, item in current.items():
        old = previous.get(key, {})
        item["missing_alerted"] = False
        item.pop("missing_detected_at", None)
        merged[key] = item

    # Keep absent entries in history; otherwise the monitor would forget them.
    for key in removed_keys:
        if key not in merged:
            merged[key] = previous[key]

    state["results"] = merged
    state["last_successful_check"] = now
    state["last_result_count"] = len(current)
    state["last_removal_count"] = len(removed_keys)
    save_state(state)

    log.info(
        "Check complete: current=%d removed=%d new_or_returned=%d alerts_sent=%d",
        len(current), len(removed_keys), len(returned_keys), alerts_sent,
    )
    return "checked"


if __name__ == "__main__":
    try:
        run_once()
    except Exception:
        log.exception("Monitoring run failed; state was not advanced.")
        sys.exit(1)
