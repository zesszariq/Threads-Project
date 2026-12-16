"""Read-only Threads public keyword search permission check."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

def check(brand):
    token = os.environ.get(f"{brand}_THREADS_TOKEN", "").strip()
    if not token:
        print(f"{brand}: missing token")
        return False
    params = urllib.parse.urlencode({
        "q": "thesis", "search_type": "RECENT",
        "fields": "id,username", "limit": 10,
    })
    req = urllib.request.Request(
        "https://graph.threads.com/v1.0/keyword_search?" + params,
        headers={"Authorization": "Bearer " + token},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.load(response).get("data", [])
        print(f"{brand}: search succeeded; results={len(data)}")
        return True
    except urllib.error.HTTPError as exc:
        try:
            error = json.loads(exc.read()).get("error", {})
            code = error.get("code", "unknown")
        except (ValueError, AttributeError):
            code = "unknown"
        print(f"{brand}: search failed; HTTP={exc.code}; API code={code}")
    except (urllib.error.URLError, TimeoutError, ValueError):
        print(f"{brand}: search request failed")
    return False

if __name__ == "__main__":
    results = [check(brand) for brand in ("NINJA", "A4U", "PIRATE")]
    print("Public search access also requires Meta approval. A successful request alone does not prove access to other users' posts.")
    raise SystemExit(0 if all(results) else 1)
