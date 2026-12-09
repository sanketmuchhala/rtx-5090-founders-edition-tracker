"""Append-only daily check history committed through GitHub's Contents API."""
import base64
import csv
import io
import json
import time
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPOSITORY = "sanketmuchhala/rtx-5090-founders-edition-tracker"
BRANCH = "main"
ROOT = f"https://api.github.com/repos/{REPOSITORY}/contents"
FIELDS = [
    "event_id", "event_at", "observation_checked_at", "requested_by", "check_source", "action",
    "nvidia_status", "nvidia_price_usd", "best_buy_status", "best_buy_price_usd",
    "newegg_status", "newegg_price_usd", "walmart_status", "walmart_price_usd",
]


def make_record(result, *, requested_by, cached=False):
    now = datetime.now(timezone.utc).isoformat()
    checked_at = result.get("checked_at", "")
    action = "reused_recent_result" if cached else "retailer_check"
    record = {
        "event_id": f"{checked_at}|{requested_by}|{action}",
        "event_at": now,
        "observation_checked_at": checked_at,
        "requested_by": requested_by,
        "check_source": result.get("check_source", requested_by),
        "action": action,
    }
    for retailer in ("nvidia", "best_buy", "newegg", "walmart"):
        item = result.get(retailer) or {}
        record[f"{retailer}_status"] = item.get("status", "unknown")
        record[f"{retailer}_price_usd"] = item.get("price_usd") or ""
    return record


def _request(method, url, token, body=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "rtx-5090-tracker-check-history",
    }
    data = json.dumps(body).encode("utf-8") if body is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def append_record(record, token):
    """Commit exactly one daily dataset file; retry optimistic update conflicts."""
    if not token:
        raise RuntimeError("TRACKER_GITHUB_TOKEN is not configured")
    date = datetime.fromisoformat(record["event_at"]).astimezone(timezone.utc).date().isoformat()
    path = f"data/check-history/{date}.csv"
    url = f"{ROOT}/{path}"
    new_row = io.StringIO(newline="")
    csv.DictWriter(new_row, fieldnames=FIELDS, lineterminator="\n").writerow(record)

    for attempt in range(5):
        sha = None
        try:
            file_info = _request("GET", f"{url}?ref={BRANCH}", token)
            sha = file_info["sha"]
            previous = base64.b64decode(file_info["content"]).decode("utf-8")
        except HTTPError as exc:
            if exc.code != 404:
                raise
            previous = ""

        if record["event_id"] in previous:
            return {"path": path, "commit": None, "duplicate": True}
        if not previous:
            output = io.StringIO(newline="")
            writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerow(record)
            content = output.getvalue()
        else:
            content = previous.rstrip("\n") + "\n" + new_row.getvalue()
        payload = {
            "message": f"data: record retailer check {record['event_at']}",
            "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
            "branch": BRANCH,
            "committer": {"name": "rtx-5090-tracker-bot", "email": "rtx-5090-tracker-bot@users.noreply.github.com"},
        }
        if sha:
            payload["sha"] = sha
        try:
            result = _request("PUT", url, token, payload)
            return {"path": path, "commit": (result.get("commit") or {}).get("sha"), "duplicate": False}
        except HTTPError as exc:
            if exc.code not in (409, 422) or attempt == 4:
                raise
            time.sleep(0.25 * (attempt + 1))
    raise RuntimeError("Could not append the check record after retrying GitHub update conflicts")
