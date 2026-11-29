"""
Understat smoke test — fetches shot data directly from understat.com
without the understat package, using requests + JSON extraction.
Understat embeds data as JSON inside <script> tags on each page.
"""

import json
import re
import sys
import requests

BASE = "https://understat.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (research/analytics; contact: see readme)"}
TIMEOUT = 15


def extract_json_var(html: str, var_name: str) -> list | dict | None:
    pattern = rf"var {var_name}\s*=\s*JSON\.parse\('(.+?)'\)"
    m = re.search(pattern, html)
    if not m:
        return None
    raw = m.group(1)
    # Understat encodes the JSON with unicode escapes
    decoded = raw.encode("utf-8").decode("unicode_escape")
    return json.loads(decoded)


def fetch_team_shots(team: str = "Manchester_United", season: int = 2023) -> dict:
    url = f"{BASE}/team/{team}/{season}"
    print(f"GET {url}")
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    print(f"  Status: {r.status_code}  Size: {len(r.text):,} chars")
    if r.status_code != 200:
        return {"error": r.status_code}

    shots = extract_json_var(r.text, "shotsData")
    dates_data = extract_json_var(r.text, "datesData")

    result = {
        "url": url,
        "status": r.status_code,
        "shots_found": shots is not None,
        "dates_found": dates_data is not None,
    }

    if shots:
        home = shots.get("h", [])
        away = shots.get("a", [])
        all_shots = home + away
        result["n_shots_home"] = len(home)
        result["n_shots_away"] = len(away)
        result["n_shots_total"] = len(all_shots)
        if all_shots:
            sample = all_shots[0]
            result["sample_shot_keys"] = list(sample.keys())
            result["sample_shot"] = sample
            # Check for xG field
            result["xg_field_present"] = "xG" in sample
            result["xg_sample_value"] = sample.get("xG")
            result["coordinate_x_sample"] = sample.get("X")
            result["coordinate_y_sample"] = sample.get("Y")

    if dates_data:
        result["n_matches"] = len(dates_data)
        if dates_data:
            result["sample_match"] = dates_data[0]

    return result


if __name__ == "__main__":
    team = sys.argv[1] if len(sys.argv) > 1 else "Manchester_United"
    season = int(sys.argv[2]) if len(sys.argv) > 2 else 2023
    result = fetch_team_shots(team, season)
    print(json.dumps(result, indent=2, default=str))
