"""Read-only Threads search diagnostics. No tokens or post text are logged."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

BRANDS = ("NINJA", "A4U", "PIRATE")
OWN_NAMES = {"assignment_ninja", "assignment4u_", "assignmentpirate"}
TARGET_QUERY = os.environ.get("TARGET_QUERY", "").strip() or "assignment"
TARGET_USERNAME = os.environ.get("TARGET_USERNAME", "").strip().lower().lstrip("@")
MAX_PAGES = 3

def check(brand):
    token = os.environ.get(f"{brand}_THREADS_TOKEN", "").strip()
    if not token:
        print(f"{brand}: missing token")
        return False
    counts = Counter()
    seen_ids = set()
    seen_cursors = set()
    cursor = None
    for page in range(1, MAX_PAGES + 1):
        params = {"q": TARGET_QUERY, "search_type": "RECENT",
                  "fields": "id,username,text,permalink", "limit": 50}
        if cursor:
            params["after"] = cursor
        req = urllib.request.Request(
            "https://graph.threads.net/keyword_search?" + urllib.parse.urlencode(params),
            headers={"Authorization": "Bearer " + token})
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.load(response)
            data = payload.get("data", [])
            for item in data:
                post_id = item.get("id")
                if post_id and post_id in seen_ids:
                    continue
                if post_id:
                    seen_ids.add(post_id)
                name = str(item.get("username") or "").lower().lstrip("@")
                bucket = name if name in OWN_NAMES else ("external" if name else "unknown")
                counts[bucket] += 1
                if TARGET_USERNAME and name == TARGET_USERNAME:
                    counts["target_matches"] += 1
            paging = payload.get("paging") or {}
            cursor = (paging.get("cursors") or {}).get("after") if paging.get("next") else None
            print(f"{brand}: page={page}; results={len(data)}; next={bool(cursor)}")
            if not cursor or cursor in seen_cursors:
                break
            seen_cursors.add(cursor)
        except urllib.error.HTTPError as exc:
            try:
                code = json.loads(exc.read()).get("error", {}).get("code", "unknown")
            except (ValueError, AttributeError):
                code = "unknown"
            print(f"{brand}: HTTP={exc.code}; API code={code}")
            return False
        except (urllib.error.URLError, TimeoutError, ValueError):
            print(f"{brand}: request failed")
            return False
    print(f"{brand}: own={sum(counts[n] for n in OWN_NAMES)}; "
          f"by_brand={dict((n, counts[n]) for n in sorted(OWN_NAMES))}; "
          f"external={counts['external']}; unknown={counts['unknown']}; "
          f"target_matches={counts['target_matches']}")
    if not counts["external"]:
        print(f"{brand}: external access inconclusive")
    return counts["external"] > 0

if __name__ == "__main__":
    results = [check(brand) for brand in BRANDS]
    print("Read-only. No replies published.")
    raise SystemExit(0 if all(results) else 1)
