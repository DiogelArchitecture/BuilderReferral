"""followup command — generate and log due follow-ups for today."""
import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path

import anthropic

from config import FOLLOWUP_2_DAYS, MAX_FOLLOWUPS, ZOHO_PARTNER_TAG
from commands import zoho

CACHE_DIR = Path(__file__).parent.parent / "research_cache"
TEMPLATES_DIR = Path(__file__).parent.parent / "templates"
LOGS_DIR = Path(__file__).parent.parent / "logs"
BUILDERS_FILE = Path(__file__).parent.parent / "data" / "builders.json"

LOG_FILE = LOGS_DIR / "activity.log"
logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

SKIP_STAGES = {"responded", "meeting_booked", "met", "active_partner", "no_response_paused", "not_a_fit"}

SYSTEM_PROMPT = (
    "You are writing a personal business email on behalf of Adam Mokhtar, director "
    "of Diogel Architecture / RePlanIt, a UK residential architecture firm. Adam is "
    "a real person writing to another local business owner. The email must sound "
    "like a human wrote it — direct, brief, peer-to-peer. UK spelling. No "
    "marketing language. No filler sentences. Short paragraphs. If you cannot write "
    "a convincing personalised opener from the research data provided, write "
    '"INSUFFICIENT_DATA" and Adam will write the opener himself.'
)


def load_profile(builder_id: str) -> dict | None:
    path = CACHE_DIR / f"{builder_id}.json"
    return json.loads(path.read_text()) if path.exists() else None


def load_builders() -> dict:
    """Return builders keyed by crm_contact_id."""
    builders = json.loads(BUILDERS_FILE.read_text())
    return {b["crm_contact_id"]: b for b in builders if b.get("crm_contact_id")}


def determine_followup_number(stage: str) -> int | None:
    if stage == "first_contact_sent":
        return 1
    if stage == "followup_1_sent":
        return 2
    return None


def generate_personalised_followup(
    template_text: str,
    profile: dict | None,
    builder: dict,
    first_contact_date: str,
    followup_num: int,
) -> str:
    sender_name = os.environ.get("SENDER_NAME", "Adam Mokhtar")
    sender_phone = os.environ.get("SENDER_PHONE", "")

    if profile is None and followup_num == 1:
        # minimal personalisation from builder record
        first_name = builder.get("name", "").split()[0] if builder.get("name") else "there"
        return (
            template_text
            .replace("{{FIRST_NAME}}", first_name)
            .replace("{{COMPANY}}", builder.get("company", ""))
            .replace("{{FIRST_CONTACT_DATE}}", first_contact_date or "recently")
            .replace("{{SENDER_NAME}}", sender_name)
            .replace("{{SENDER_PHONE}}", sender_phone)
        )

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    user_prompt = f"""
Personalise this follow-up email for the builder below.

FOLLOW-UP TEMPLATE:
{template_text}

RESEARCH PROFILE:
{json.dumps(profile or {}, indent=2)}

BUILDER RECORD:
{json.dumps(builder, indent=2)}

FIRST CONTACT DATE: {first_contact_date or 'unknown'}

SENDER NAME: {sender_name}
SENDER PHONE: {sender_phone}

Instructions:
- Replace all template variables with real values.
- Keep it short. Do not add content that isn't in the template.
- Output only the email text. No preamble.
"""
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=512,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return message.content[0].text.strip()


def run() -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    today = date.today()

    print(f"Running follow-ups for {today.isoformat()}…")
    print("Refreshing Zoho token…")
    token = zoho.refresh_access_token()

    contacts = zoho.search_contacts(token, ZOHO_PARTNER_TAG)
    builders_by_crm = load_builders()

    due = []
    for contact in contacts:
        stage = contact.get("Partner_Stage") or ""
        if stage in SKIP_STAGES:
            continue
        next_date_str = contact.get("Next_Followup_Date") or ""
        if not next_date_str:
            continue
        next_date = date.fromisoformat(next_date_str)
        if next_date <= today:
            due.append(contact)

    if not due:
        print("No follow-ups due today.")
        return

    print(f"\n{len(due)} follow-up(s) due:\n")
    digest_lines = [f"FOLLOW-UP DIGEST — {today.isoformat()}", "=" * 60, ""]

    for contact in due:
        crm_id = contact["id"]
        company = contact.get("Account_Name") or f"{contact.get('First_Name','')} {contact.get('Last_Name','')}".strip()
        stage = contact.get("Partner_Stage") or "first_contact_sent"
        first_contact_date = contact.get("First_Contact_Date") or ""

        followup_num = determine_followup_number(stage)
        if followup_num is None:
            print(f"  Skipping {company} — stage '{stage}' not actionable")
            continue

        builder = builders_by_crm.get(crm_id, {})
        builder_id = builder.get("id", crm_id)
        profile = load_profile(builder_id)

        template_name = f"followup_{followup_num}.txt"
        template_text = (TEMPLATES_DIR / template_name).read_text()

        print(f"  Generating follow-up {followup_num} for {company}…")
        email_text = generate_personalised_followup(
            template_text, profile, builder, first_contact_date, followup_num
        )

        # Determine next stage and next date
        if followup_num >= MAX_FOLLOWUPS:
            new_stage = "no_response_paused"
            new_next_date = None
        else:
            new_stage = f"followup_{followup_num}_sent"
            days_offset = FOLLOWUP_2_DAYS - 10 if followup_num == 1 else 0
            new_next_date = (today + timedelta(days=days_offset)).isoformat()

        # Update CRM contact
        update_fields: dict = {"Partner_Stage": new_stage}
        if new_next_date:
            update_fields["Next_Followup_Date"] = new_next_date
        zoho.update_contact(token, crm_id, update_fields)

        # Create next task if not paused
        if new_next_date:
            task_subject = f"Builder referral follow-up {followup_num + 1} — {company}"
            zoho.create_task(token, task_subject, date.fromisoformat(new_next_date), crm_id, email_text)

        logging.info("followup_%s_sent crm_id=%s builder_id=%s", followup_num, crm_id, builder_id)

        block = f"{'─' * 60}\nFOLLOW-UP {followup_num} — {company} (stage: {new_stage})\n{'─' * 60}\n{email_text}\n"
        print(block)
        digest_lines.append(block)

    digest_path = LOGS_DIR / f"followups_{today.isoformat()}.txt"
    digest_path.write_text("\n".join(digest_lines))
    print(f"\nDigest saved to {digest_path}")
