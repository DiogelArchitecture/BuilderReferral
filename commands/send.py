"""send command — log a send and create/update Zoho CRM records."""
import json
import logging
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from config import FOLLOWUP_1_DAYS, FOLLOWUP_2_DAYS, ZOHO_PARTNER_TAG
from commands import zoho

BUILDERS_FILE = Path(__file__).parent.parent / "data" / "builders.json"
CACHE_DIR = Path(__file__).parent.parent / "research_cache"
TEMPLATES_DIR = Path(__file__).parent.parent / "templates"
LOG_FILE = Path(__file__).parent.parent / "logs" / "activity.log"

logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


def load_builder(builder_id: str) -> dict:
    builders = json.loads(BUILDERS_FILE.read_text())
    for b in builders:
        if b["id"] == builder_id:
            return b
    sys.exit(f"Builder '{builder_id}' not found in builders.json")


def save_crm_id(builder_id: str, crm_id: str) -> None:
    builders = json.loads(BUILDERS_FILE.read_text())
    for b in builders:
        if b["id"] == builder_id:
            b["crm_contact_id"] = crm_id
    BUILDERS_FILE.write_text(json.dumps(builders, indent=2))


def load_profile(builder_id: str) -> dict | None:
    path = CACHE_DIR / f"{builder_id}.json"
    if path.exists():
        return json.loads(path.read_text())
    return None


def split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split()
    if len(parts) >= 2:
        return parts[0], " ".join(parts[1:])
    return full_name, ""


def handle_first_contact(builder: dict, profile: dict | None, token: str) -> None:
    today = date.today()
    followup_date = today + timedelta(days=FOLLOWUP_1_DAYS)

    director = (profile or {}).get("director_name") or builder.get("name", "")
    first, last = split_name(director)
    email = (profile or {}).get("contact_email") or builder.get("email", "")
    phone = (profile or {}).get("contact_phone") or builder.get("phone", "")
    geography = (profile or {}).get("geography") or builder.get("geography", "")
    summary = (profile or {}).get("recent_work_signals") or builder.get("notes", "")

    crm_fields = {
        "First_Name": first,
        "Last_Name": last or builder["company"],
        "Account_Name": builder["company"],
        "Email": email,
        "Phone": phone,
        "Partner_Stage": "first_contact_sent",
        "First_Contact_Date": today.isoformat(),
        "Next_Followup_Date": followup_date.isoformat(),
        "Partner_Geography": geography,
        "Description": summary[:255] if summary else "",
    }
    # remove blank optional fields so Zoho doesn't complain
    crm_fields = {k: v for k, v in crm_fields.items() if v not in (None, "")}

    print(f"  Creating/updating Zoho Contact for {builder['company']}…")
    crm_id = zoho.upsert_contact(token, crm_fields)
    print(f"  Contact ID: {crm_id}")

    zoho.add_tag(token, crm_id, ZOHO_PARTNER_TAG)

    # load follow-up draft if it exists
    fu1_draft_path = CACHE_DIR / f"{builder['id']}_draft_fu1.txt"
    fu1_text = fu1_draft_path.read_text() if fu1_draft_path.exists() else "(draft not generated yet)"

    task_subject = f"Builder referral follow-up 1 — {builder['company']}"
    print(f"  Creating Task: {task_subject}…")
    zoho.create_task(token, task_subject, followup_date, crm_id, fu1_text)

    save_crm_id(builder["id"], crm_id)
    logging.info("first_contact_sent builder_id=%s crm_id=%s", builder["id"], crm_id)
    print(f"\nLogged. Next follow-up due: {followup_date.isoformat()}")


def handle_met_in_person(builder: dict, profile: dict | None, token: str) -> None:
    today = date.today()

    met_how = input("How did you meet? (e.g. 'chat on the phone', 'meet at the site visit'): ").strip()
    meeting_note = input("Meeting note (free text for the email): ").strip()

    geography = (profile or {}).get("geography") or builder.get("geography", "")
    director = (profile or {}).get("director_name") or builder.get("name", "")
    first, _ = split_name(director)

    template = (TEMPLATES_DIR / "met_in_person.txt").read_text()
    sender_name = os.environ.get("SENDER_NAME", "Adam Mokhtar")

    email_text = (
        template
        .replace("{{FIRST_NAME}}", first)
        .replace("{{MET_HOW}}", met_how)
        .replace("{{MEETING_NOTE}}", meeting_note)
        .replace("{{GEOGRAPHY}}", geography)
        .replace("{{SENDER_NAME}}", sender_name)
    )

    print(f"\n{'─' * 60}")
    print("DRAFT — met_in_person")
    print(f"{'─' * 60}\n")
    print(email_text)
    print(f"{'─' * 60}\n")

    crm_id = builder.get("crm_contact_id")
    if crm_id:
        zoho.update_contact(token, crm_id, {
            "Partner_Stage": "met",
            "Next_Followup_Date": None,
        })
        logging.info("met_in_person builder_id=%s crm_id=%s", builder["id"], crm_id)
        print("CRM updated: stage → met")
    else:
        print("No CRM record found. Run 'send --template first_contact' first.")


def run(builder_id: str, template: str) -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    builder = load_builder(builder_id)
    profile = load_profile(builder_id)

    print(f"Refreshing Zoho token…")
    token = zoho.refresh_access_token()

    if template == "first_contact":
        handle_first_contact(builder, profile, token)
    elif template == "met_in_person":
        handle_met_in_person(builder, profile, token)
    else:
        sys.exit(f"Unknown template '{template}'. Valid options: first_contact, met_in_person")
