"""draft command — generate a personalised first-contact email."""
import json
import os
import sys
from pathlib import Path

import anthropic

CACHE_DIR = Path(__file__).parent.parent / "research_cache"
TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

SYSTEM_PROMPT = (
    "You are writing a personal business email on behalf of Adam Mokhtar, director "
    "of Diogel Architecture / RePlanIt, a UK residential architecture firm. Adam is "
    "a real person writing to another local business owner. The email must sound "
    "like a human wrote it — direct, brief, peer-to-peer. UK spelling. No "
    "marketing language. No filler sentences. Short paragraphs. If you cannot write "
    "a convincing personalised opener from the research data provided, write "
    '"INSUFFICIENT_DATA" and Adam will write the opener himself.'
)

VALUE_EXCHANGE = """
Diogel offers builders two things:
1. Warm client referrals — when a Diogel client needs a builder for their approved project, Adam recommends from his partner list.
2. Design credibility — builders who partner with a regulated architect win more work because homeowners trust the combination.

Builders offer Diogel one thing:
- Warm homeowner referrals — when a homeowner asks their builder "do I need an architect?", the builder says "speak to Adam".

This is not a sponsorship, a directory listing, or a paid arrangement. It is a genuine mutual referral partnership between local trades. The outreach tone must reflect this — peer to peer, one business to another, not supplier to customer.
"""

TONE_RULES = """
Tone rules (non-negotiable):
- First person, from Adam, not from the company
- Short sentences. No waffle.
- Never use: "I hope this email finds you well", "I wanted to reach out", "please don't hesitate", "leverage", "synergy", "touch base"
- Never mention fees, packages, or prices in outreach
- Never attach anything to first contact
- UK spelling throughout
- Read at Grade 4 level — a builder skimming on a phone should get it in 10 seconds
- The email should not sound like it was written by a marketing department
- If in doubt, make it shorter
"""


def load_profile(builder_id: str) -> dict:
    path = CACHE_DIR / f"{builder_id}.json"
    if not path.exists():
        sys.exit(f"No research profile found for {builder_id}. Run: python main.py research {builder_id}")
    return json.loads(path.read_text())


def run(builder_id: str) -> None:
    profile = load_profile(builder_id)
    template = (TEMPLATES_DIR / "first_contact.txt").read_text()

    sender_name = os.environ.get("SENDER_NAME", "Adam Mokhtar")
    sender_email = os.environ.get("SENDER_EMAIL", "adam@diogelarchitecture.co.uk")
    sender_phone = os.environ.get("SENDER_PHONE", "")

    user_prompt = f"""
Using the research profile and template below, write a personalised first-contact email.

RESEARCH PROFILE:
{json.dumps(profile, indent=2)}

TEMPLATE (use as structure — do not copy verbatim):
{template}

CORE VALUE EXCHANGE:
{VALUE_EXCHANGE}

{TONE_RULES}

SENDER DETAILS:
Name: {sender_name}
Email: {sender_email}
Phone: {sender_phone}

Instructions:
- Write the complete email including subject line.
- Replace {{{{PERSONALISATION_OPENER}}}} with a 2–3 sentence opener specific to this builder.
- The opener must reference something real from the research profile.
- If there is no strong hook, write only: INSUFFICIENT_DATA
- Replace all template variables with real values from the profile and sender details.
- Output only the email text. No preamble, no commentary.
"""

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    draft = message.content[0].text.strip()

    out_path = CACHE_DIR / f"{builder_id}_draft_first.txt"
    out_path.write_text(draft)

    print(f"\n{'─' * 60}")
    print(f"DRAFT — {profile.get('company', builder_id)}")
    print(f"{'─' * 60}\n")
    print(draft)
    print(f"\n{'─' * 60}")
    print(f"Draft saved to {out_path}")
