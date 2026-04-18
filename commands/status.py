"""status command — print pipeline summary table."""
import json
from datetime import date
from pathlib import Path

from config import STAGES, ZOHO_PARTNER_TAG
from commands import zoho

BUILDERS_FILE = Path(__file__).parent.parent / "data" / "builders.json"
LOGS_DIR = Path(__file__).parent.parent / "logs"

ACTIVE_STAGES = {"responded", "meeting_booked", "met", "active_partner"}
PAUSED_STAGES = {"no_response_paused", "not_a_fit"}
IN_SEQUENCE_STAGES = {"first_contact_sent", "followup_1_sent", "followup_2_sent"}


def run() -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    today = date.today()

    builders = json.loads(BUILDERS_FILE.read_text())
    crm_map: dict[str, dict] = {}

    # Try to get live CRM data; fall back to local builders.json if Zoho is unavailable
    try:
        print("Refreshing Zoho token…")
        token = zoho.refresh_access_token()
        contacts = zoho.search_contacts(token, ZOHO_PARTNER_TAG)
        for c in contacts:
            crm_map[c["id"]] = c
        print(f"Retrieved {len(contacts)} CRM contacts.\n")
    except Exception as exc:
        print(f"Warning: Zoho unavailable ({exc}). Showing local data only.\n")

    rows = []
    counts = {"active_partner": 0, "in_sequence": 0, "paused": 0, "not_contacted": 0}

    for b in builders:
        crm_id = b.get("crm_contact_id")
        crm_record = crm_map.get(crm_id) if crm_id else None

        if crm_record:
            stage = crm_record.get("Partner_Stage") or "not_contacted"
            next_date = crm_record.get("Next_Followup_Date") or ""
        else:
            stage = "not_contacted"
            next_date = ""

        due_display = "—"
        if next_date:
            try:
                d = date.fromisoformat(next_date)
                due_display = d.strftime("%-d %b")
            except ValueError:
                due_display = next_date

        rows.append((b["id"], b["company"], stage, due_display))

        if stage == "active_partner":
            counts["active_partner"] += 1
        elif stage in IN_SEQUENCE_STAGES:
            counts["in_sequence"] += 1
        elif stage in PAUSED_STAGES:
            counts["paused"] += 1
        else:
            counts["not_contacted"] += 1

    header = f"BUILDER REFERRAL STATUS — {today.strftime('%-d %B %Y')}"
    divider = "─" * 72
    col_fmt = " {:<6}  {:<30}  {:<22}  {}"

    lines = [
        header,
        divider,
        col_fmt.format("ID", "Company", "Stage", "Due"),
        divider,
    ]

    # Sort by stage order then company name
    stage_order = {s: i for i, s in enumerate(STAGES)}
    rows.sort(key=lambda r: (stage_order.get(r[2], 99), r[1]))

    for bid, company, stage, due in rows:
        lines.append(col_fmt.format(bid, company[:30], stage[:22], due))

    lines += [
        divider,
        f" Active partners: {counts['active_partner']}  |  "
        f"In sequence: {counts['in_sequence']}  |  "
        f"Paused: {counts['paused']}  |  "
        f"Not contacted: {counts['not_contacted']}",
    ]

    output = "\n".join(lines)
    print(output)

    out_path = LOGS_DIR / f"status_{today.isoformat()}.txt"
    out_path.write_text(output)
    print(f"\nSaved to {out_path}")
