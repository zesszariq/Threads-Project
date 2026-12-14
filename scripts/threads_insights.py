#!/usr/bin/env python3
"""Read Threads account insights for the three configured brands.

Prints aggregate metrics only. Never prints access tokens or raw API responses.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API_ROOT = "https://graph.threads.net/v1.0"
METRICS = "views,likes,replies,reposts,quotes,clicks,followers_count"


class InsightsError(Exception):
    pass


def api_get(path: str, token: str, params: dict[str, str] | None = None) -> dict:
    query = urllib.parse.urlencode(params or {})
    url = f"{API_ROOT}/{path.lstrip('/')}" + (f"?{query}" if query else "")
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            error_body = json.loads(exc.read().decode("utf-8"))
            error = error_body.get("error", {})
            detail = f" code={error.get('code', 'unknown')} type={error.get('type', 'unknown')}"
        except Exception:
            detail = ""
        raise InsightsError(f"HTTP {exc.code}.{detail}") from None
    except urllib.error.URLError as exc:
        raise InsightsError(f"Network error: {exc.reason}") from None
    except (ValueError, UnicodeError):
        raise InsightsError("Request header rejected; check this token secret for whitespace or unsupported characters.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise InsightsError("Meta returned an unreadable response.") from None
    if not isinstance(payload, dict):
        raise InsightsError("Meta returned an unexpected response.")
    if "error" in payload:
        error = payload["error"]
        raise InsightsError(
            f"API error code={error.get('code', 'unknown')} "
            f"type={error.get('type', 'unknown')}"
        )
    return payload


def as_number(value):
    if isinstance(value, (int, float)):
        return value
    return None


def read_metric_value(item: dict, name: str):
    total = item.get("total_value", {}).get("value")
    if isinstance(total, dict):
        return total
    numeric_total = as_number(total)
    if numeric_total is not None:
        return numeric_total

    values = item.get("values", [])
    extracted = [as_number(row.get("value")) for row in values if isinstance(row, dict)]
    extracted = [value for value in extracted if value is not None]
    if not extracted:
        return None
    if name == "followers_count":
        return extracted[-1]
    return sum(extracted)


def format_number(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (int, float)):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    return "unavailable"


def top_demographics(item: dict):
    value = item.get("total_value", {}).get("value")
    if value is None:
        rows = item.get("values", [])
        value = rows[-1].get("value") if rows and isinstance(rows[-1], dict) else None
    if isinstance(value, dict):
        pairs = [(key, val) for key, val in value.items() if as_number(val) is not None]
        pairs.sort(key=lambda pair: pair[1], reverse=True)
        return ", ".join(f"{key} {format_number(val)}" for key, val in pairs[:5])
    return "unavailable"


def check_brand(label: str, token: str, expected: str, since: str, until: str) -> bool:
    print(f"\n[{label}]")
    if not token:
        print("FAILED: access-token secret is missing.")
        return False
    if not expected:
        print("FAILED: expected-username variable is missing.")
        return False
    token = token.strip()
    if any(character.isspace() for character in token):
        print("FAILED: access-token secret contains internal whitespace; save the token without spaces or line breaks.")
        return False

    try:
        account = api_get("me", token, {"fields": "id,username"})
        username = str(account.get("username", ""))
        if username.casefold() != expected.lstrip("@").casefold():
            print("FAILED: token identity does not match the configured username.")
            return False
        print(f"Account identity: @{username} (verified)")

        insights = api_get(
            "me/threads_insights",
            token,
            {
                "metric": METRICS,
                "since": since,
                "until": until,
            },
        )
        items = {row.get("name"): row for row in insights.get("data", []) if isinstance(row, dict)}
        metrics = []
        for name in METRICS.split(","):
            value = read_metric_value(items.get(name, {}), name)
            metrics.append(f"{name}={format_number(value)}")
        print("Period totals/current count: " + ", ".join(metrics))

        try:
            demographics = api_get(
                "me/threads_insights",
                token,
                {"metric": "follower_demographics", "breakdown": "country"},
            )
            rows = [row for row in demographics.get("data", []) if row.get("name") == "follower_demographics"]
            if rows:
                print("Top follower countries: " + top_demographics(rows[0]))
            else:
                print("Follower-country breakdown: unavailable from this account.")
        except InsightsError as exc:
            print(f"Follower-country breakdown unavailable: {exc}")

        return True
    except InsightsError as exc:
        print(f"FAILED: {exc}")
        if "code=" in str(exc):
            print("If this is a permission error, grant threads_manage_insights to this app and refresh this account's token.")
        return False


def main() -> int:
    try:
        days = int(os.environ.get("INSIGHTS_DAYS", "30"))
    except ValueError:
        print("INSIGHTS_DAYS must be an integer.")
        return 2
    if days not in (7, 30, 90):
        print("INSIGHTS_DAYS must be 7, 30, or 90.")
        return 2

    now = datetime.now(timezone.utc)
    since = str(int((now - timedelta(days=days)).timestamp()))
    until = str(int(now.timestamp()))
    print(f"Threads Insights, read-only; trailing {days} days (UTC).")
    print("No posts are created or changed. Active-time data is not exposed by this API.")
    brands = [
        (
            "Ninja",
            os.environ.get("NINJA_THREADS_TOKEN", ""),
            os.environ.get("NINJA_EXPECTED_USERNAME", ""),
        ),
        (
            "A4U",
            os.environ.get("A4U_THREADS_TOKEN", ""),
            os.environ.get("A4U_EXPECTED_USERNAME", ""),
        ),
        (
            "Pirate",
            os.environ.get("PIRATE_THREADS_TOKEN", ""),
            os.environ.get("PIRATE_EXPECTED_USERNAME", ""),
        ),
    ]
    results = [check_brand(*brand, since, until) for brand in brands]
    print(f"\nResult: {sum(results)}/{len(results)} account(s) returned insights.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
