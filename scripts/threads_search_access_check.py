"""Read-only diagnostic for public Threads keyword search."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

BRANDS = ("NINJA", "A4U", "PIRATE")
OWN_NAMES = {"assignment_ninja", "assignment4u_", "assignmentpirate"}
QUERIES = ("thesis", "assignment", "student", "FYP")
TARGET_QUERY = os.environ.get("TARGET_QUERY", "").strip()
TARGET_USERNAME = os.environ.get("TARGET_USERNAME", "").strip().lower().lstrip("@")

def check(brand):
    token = os.environ.get(f"{brand}_THREADS_TOKEN", "").strip()
    if not token:
        print(f"{brand}: missing token")
        return False
    successful = False
    external_found = False
    for query in ((TARGET_QUERY,) if TARGET_QUERY else QUERIES):
        params = urllib.parse.urlencode({
            "q": query, "search_type": "RECENT",
            "fields": "id,username,text,permalink", "limit": 50,
        })
        req = urllib.request.Request(
            "https://graph.threads.net/keyword_search?" + params,
            headers={"Authorization": "Bearer " + token},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.load(response).get("data", [])
            successful = True
            named = [item["username"].lower().lstrip("@") for item in data
                     if isinstance(item.get("username"), str) and item["username"]]
            external = sum(name not in OWN_NAMES for name in named)
            external_found = external_found or external > 0
            if TARGET_USERNAME:
                matches = sum(name == TARGET_USERNAME for name in named)
                print(f"{brand}: known author matches={matches}")
            print(f"{brand}: query={query}; results={len(data)}; "
                  f"named={len(named)}; other accounts={external}")
        except urllib.error.HTTPError as exc:
            try:
                code = json.loads(exc.read()).get("error", {}).get("code", "unknown")
            except (ValueError, AttributeError):
                code = "unknown"
            print(f"{brand}: query={query}; HTTP={exc.code}; API code={code}")
            if exc.code in (401, 403):
                return False
        except (urllib.error.URLError, TimeoutError, ValueError):
            print(f"{brand}: query={query}; request failed")
    if not external_found:
        print(f"{brand}: outside-account access remains unverified")
    return successful and external_found

if __name__ == "__main__":
    results = [check(brand) for brand in BRANDS]
    print("Read-only check. No replies published. No post text or tokens logged.")
    raise SystemExit(0 if all(results) else 1)
