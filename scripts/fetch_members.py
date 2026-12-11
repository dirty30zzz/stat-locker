"""
Downloads the current members of Congress from the official Congress.gov API
and saves them to data/members.json.

Uses only built-in Python, so nothing needs to be installed.
The API key is read from a GitHub secret named CONGRESS_API_KEY.
"""

import json
import os
import sys
import time
import urllib.request
import urllib.parse

CONGRESS = 119          # the current Congress (2025-2026)
PAGE_SIZE = 250
API_ROOT = "https://api.congress.gov/v3"
OUTPUT_FILE = "data/members.json"


def get_json(path, params):
    """Ask the Congress.gov API for one page of data, retrying a few times."""
    params = dict(params)
    params["api_key"] = os.environ["CONGRESS_API_KEY"]
    params["format"] = "json"
    url = f"{API_ROOT}{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return json.load(response)
        except Exception as error:
            print(f"  Request failed ({error}); retrying...")
            time.sleep(5 * (attempt + 1))
    sys.exit("Could not reach the Congress.gov API after several tries.")


def as_list(value):
    """The API sometimes wraps lists as {'item': [...]}. This unwraps either form."""
    if isinstance(value, dict):
        value = value.get("item", [])
    if isinstance(value, dict):
        value = [value]
    return value or []


def tidy(raw):
    """Keep only the fields the site needs, in the same shape for every member."""
    terms = as_list(raw.get("terms"))
    latest = terms[-1] if terms else {}
    start_years = [t.get("startYear") for t in terms if t.get("startYear")]
    chamber = latest.get("chamber", "")
    return {
        "id": raw.get("bioguideId"),
        "name": raw.get("name"),                      # "Last, First" as Congress.gov writes it
        "party": raw.get("partyName"),
        "state": raw.get("state"),
        "district": raw.get("district") if "House" in chamber else None,
        "chamber": "Senate" if "Senate" in chamber else "House",
        "inOfficeSince": min(start_years) if start_years else None,
        "photo": (raw.get("depiction") or {}).get("imageUrl"),
        "photoCredit": (raw.get("depiction") or {}).get("attribution"),
        "source": f"https://www.congress.gov/member/{raw.get('bioguideId')}",
    }


def main():
    members = []
    offset = 0
    while True:
        print(f"Fetching members {offset + 1}-{offset + PAGE_SIZE}...")
        page = get_json(
            f"/member/congress/{CONGRESS}",
            {"currentMember": "true", "limit": PAGE_SIZE, "offset": offset},
        )
        batch = page.get("members", [])
        members.extend(tidy(m) for m in batch)
        if len(batch) < PAGE_SIZE:
            break
        offset += PAGE_SIZE

    members.sort(key=lambda m: (m["state"] or "", m["chamber"], m["name"] or ""))

    # Safety check: never overwrite good data with a broken download.
    if len(members) < 500:
        sys.exit(f"Only got {len(members)} members, expected about 540. Not saving.")

    os.makedirs("data", exist_ok=True)
    with open(OUTPUT_FILE, "w") as f:
        json.dump(members, f, indent=1)
    print(f"Saved {len(members)} members to {OUTPUT_FILE}.")


if __name__ == "__main__":
    main()
