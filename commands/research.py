"""research command — scrape public sources and build a builder profile."""
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import anthropic
import requests
from bs4 import BeautifulSoup

BUILDERS_FILE = Path(__file__).parent.parent / "data" / "builders.json"
CACHE_DIR = Path(__file__).parent.parent / "research_cache"

SYSTEM_PROMPT = (
    "You are writing a personal business email on behalf of Adam Mokhtar, director "
    "of Diogel Architecture / RePlanIt, a UK residential architecture firm. Adam is "
    "a real person writing to another local business owner. The email must sound "
    "like a human wrote it — direct, brief, peer-to-peer. UK spelling. No "
    "marketing language. No filler sentences. Short paragraphs. If you cannot write "
    "a convincing personalised opener from the research data provided, write "
    '"INSUFFICIENT_DATA" and Adam will write the opener himself.'
)


def load_builder(builder_id: str) -> dict:
    builders = json.loads(BUILDERS_FILE.read_text())
    for b in builders:
        if b["id"] == builder_id:
            return b
    sys.exit(f"Builder '{builder_id}' not found in builders.json")


def fetch_website(url: str) -> str:
    if not url:
        return ""
    try:
        resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        # trim to 4000 chars to keep prompt size reasonable
        return text[:4000]
    except Exception as exc:
        print(f"  [website] Could not fetch {url}: {exc}")
        return ""


def fetch_companies_house(company_name: str) -> dict:
    try:
        resp = requests.get(
            "https://api.company-search.companieshouse.gov.uk/search/companies",
            params={"q": company_name},
            timeout=10,
        )
        if resp.status_code == 401:
            # Companies House requires an API key — skip gracefully
            print("  [companies house] API key required — skipping")
            return {}
        resp.raise_for_status()
        items = resp.json().get("items", [])
        if not items:
            return {}
        top = items[0]
        return {
            "registered_name": top.get("title"),
            "company_number": top.get("company_number"),
            "company_status": top.get("company_status"),
            "date_of_creation": top.get("date_of_creation"),
            "sic_codes": top.get("sic_codes", []),
            "registered_address": top.get("address_snippet"),
        }
    except Exception as exc:
        print(f"  [companies house] Error: {exc}")
        return {}


def synthesise_profile(builder: dict, website_text: str, ch_data: dict) -> dict:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    raw_data = {
        "builder_record": builder,
        "website_text": website_text or "(not available)",
        "companies_house": ch_data or "(not found)",
    }

    user_prompt = f"""
Given the following raw research data about a builder, produce a JSON profile.
Return ONLY valid JSON — no markdown fences, no commentary.

Raw data:
{json.dumps(raw_data, indent=2)}

Required JSON structure:
{{
  "builder_id": "<id>",
  "company": "<company name>",
  "director_name": "<name or null>",
  "geography": "<area description>",
  "specialisms": ["<list of work types>"],
  "years_trading": <integer or null>,
  "review_count": <integer or null>,
  "avg_rating": <float or null>,
  "recent_work_signals": "<string describing evidence of relevant work, or null>",
  "contact_email": "<email or null>",
  "contact_phone": "<phone or null>",
  "personalisation_hooks": ["<2-3 specific hooks for the email opener>"],
  "researched_at": "<today YYYY-MM-DD>"
}}

Rules:
- Set fields to null if you cannot find evidence. Do not invent data.
- personalisation_hooks must be grounded in the raw data above.
- If no strong hooks exist, return an empty list.
- researched_at must be today's date: {date.today().isoformat()}
"""

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    text = message.content[0].text.strip()
    # strip any accidental markdown fences
    text = re.sub(r"^```[a-z]*\n?", "", text)
    text = re.sub(r"\n?```$", "", text)
    return json.loads(text)


def run(builder_id: str) -> None:
    CACHE_DIR.mkdir(exist_ok=True)
    builder = load_builder(builder_id)
    print(f"Researching {builder['company']} ({builder_id})…")

    print("  Fetching website…")
    website_text = fetch_website(builder.get("website", ""))
    if website_text:
        print(f"  [website] Got {len(website_text)} chars")
    else:
        print("  [website] Nothing retrieved")

    print("  Querying Companies House…")
    ch_data = fetch_companies_house(builder["company"])
    if ch_data:
        print(f"  [companies house] Found: {ch_data.get('registered_name')}")
    else:
        print("  [companies house] No match found")

    print("  Synthesising profile via Anthropic…")
    profile = synthesise_profile(builder, website_text, ch_data)

    out_path = CACHE_DIR / f"{builder_id}.json"
    out_path.write_text(json.dumps(profile, indent=2))
    print(f"\nProfile saved to {out_path}")
    print(json.dumps(profile, indent=2))
