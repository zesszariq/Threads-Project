"""Read-only Threads public keyword search permission check."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

BRANDS = ("NINJA", "A4U", "PIRATE")

def check(brand, own_names):
    token = os.environ.get(f"{brand}_THREADS_TOKEN", "").strip()
    if not token:
        print(f"{brand}: missing token")
        return False
    params = urllib.parse.urlencode({
        "q": "thesis", "search_type": "RECENT",
        "fields": "id,username", "limit": 25,
    })
    req = urllib.request.Request(
        "https://graph.threads.com/v1.0/keyword_search?" + params,
        headers={"Authorization": "Bearer " + token},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.load(response).get("data", [])
        external = sum(1 for item in data if item.get("username") and
                       item["username"].lower().lstrip("@") not in own_names)
        print(f"{brand}: search succeeded; results={len(data)}; other accounts={external}")
        if not external:
            print(f"{brand}: public search access remains unverified")
        return bool(external)
    except urllib.error.HTTPError as exc:
        try:
            code = json.loads(exc.read()).get("error", {}).get("code", "unknown")
        except (ValueError, AttributeError):
            code = "unknown"
        print(f"{brand}: search failed; HTTP={exc.code}; API code={code}")
    except (urllib.error.URLError, TimeoutError, ValueError):
        print(f"{brand}: search request failed")
    return False

if __name__ == "__main__":
    own_names = {"assignment_ninja", "assignment4u_", "assignmentpirate"}
    results = [check(brand, own_names) for brand in BRANDS]
    print("Read-only check. No replies published. Zero other accounts is inconclusive.")
    raise SystemExit(0 if all(results) else 1)
