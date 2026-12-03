"""Synchronize profile image links with the last successful source card commit."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

SOURCE = "stefanobang/stefanobang123"
CARD_DIR = "profile-summary-card-output/nord_bright"
FILES = ("0-profile-details.svg", "1-languages-by-code.svg",
         "2-repository-overview.svg", "3-authored-stats.svg",
         "4-authored-monthly-activity.svg")
query = urlencode({"sha": "master", "path": CARD_DIR + "/2-repository-overview.svg", "per_page": 1})
headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-card-link-sync"}
token = os.environ.get("GH_TOKEN")
if token:
    headers["Authorization"] = "Bearer " + token
request = Request(f"https://api.github.com/repos/{SOURCE}/commits?{query}", headers=headers)
with urlopen(request, timeout=30) as response:
    commits = json.load(response)
if not isinstance(commits, list) or not commits:
    raise SystemExit("No generated card revision found")
commit = commits[0]["sha"]
if not re.fullmatch(r"[0-9a-f]{40}", commit):
    raise SystemExit("Invalid card source revision")
path = Path("README.md")
original = path.read_text(encoding="utf-8")
base = f"https://raw.githubusercontent.com/{SOURCE}/"
pattern = re.compile(r"(" + re.escape(base) + r")(?:master|[0-9a-f]{40})(/" +
                     re.escape(CARD_DIR) + r"/(?:" +
                     "|".join(re.escape(name) for name in FILES) + r"))(?:\?[^)\s]*)?")
matches = list(pattern.finditer(original))
if len(matches) != len(FILES) or {m.group(2).rsplit("/",1)[-1] for m in matches} != set(FILES):
    raise SystemExit("Expected exactly the five known card links")
updated = pattern.sub(lambda m: m.group(1) + commit + m.group(2), original)
if updated == original:
    print("Profile already references the latest card revision")
    raise SystemExit(0)
# Do not publish references until every image exists and is valid.
for name in FILES:
    url = f"{base}{commit}/{CARD_DIR}/{name}"
    with urlopen(Request(url, headers={"User-Agent":"profile-card-link-sync"}), timeout=30) as response:
        root = ET.fromstring(response.read())
    expected = "0 0 700 200" if name == FILES[0] else "0 0 340 200"
    if root.tag != "{http://www.w3.org/2000/svg}svg" or root.get("viewBox") != expected:
        raise SystemExit("Invalid source card")
    if "animation:gpsc-fade 1.2s" not in "".join(t.text or "" for t in root.iter("{http://www.w3.org/2000/svg}style")):
        raise SystemExit("Source Load animation missing")
path.write_text(updated, encoding="utf-8")
print(f"Synced five card links to source commit {commit}")
