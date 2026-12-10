# check the wiki API is working

import requests

URL = "https://runescape.wiki/api.php"
PARAMS = {
    "action": "parse",
    "page": "Zarosian I",
    "prop": "text",
    "redirects": "1",
    "format": "json",
    "formatversion": "2",
    "maxlag": "5",
}
HEADERS = {"User-Agent": "ArchTracker/1.1 (personal Python tool; https://github.com/JayHayward)"}

response = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=10)
print("HTTP status:", response.status_code)
data = response.json()
if "error" in data:
    print("Wiki said:", data["error"])
else:
    html = data["parse"]["text"]
    print("Page title:", data["parse"]["title"])
    print("Has an Artefact table:", "Artefact" in html)