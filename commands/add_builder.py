"""add_builder command — interactively add a new builder to builders.json."""
import json
import sys
from pathlib import Path

BUILDERS_FILE = Path(__file__).parent.parent / "data" / "builders.json"


def next_id(builders: list) -> str:
    ids = [b["id"] for b in builders if b["id"].startswith("b")]
    nums = []
    for bid in ids:
        try:
            nums.append(int(bid[1:]))
        except ValueError:
            pass
    next_num = max(nums, default=0) + 1
    return f"b{next_num:03d}"


def prompt(label: str, required: bool = False) -> str:
    while True:
        value = input(f"{label}: ").strip()
        if value or not required:
            return value
        print("  This field is required.")


def run() -> None:
    builders = json.loads(BUILDERS_FILE.read_text())

    print("\nAdd a new builder\n" + "─" * 40)
    company = prompt("Company name", required=True)
    name = prompt("Contact name (if known)")
    geography = prompt("Geography / town", required=True)
    postcode_prefix = prompt("Postcode prefix (e.g. LL65, CH62)")
    website = prompt("Website URL (if known)")
    notes = prompt("Notes (how you know them, source of the name)")

    new_builder = {
        "id": next_id(builders),
        "name": name,
        "company": company,
        "postcode_prefix": postcode_prefix,
        "geography": geography,
        "phone": "",
        "email": "",
        "website": website,
        "notes": notes,
        "crm_contact_id": None,
    }

    builders.append(new_builder)
    BUILDERS_FILE.write_text(json.dumps(builders, indent=2))

    print(f"\nAdded {company} as {new_builder['id']}")
    print(f"Run: python main.py research {new_builder['id']}")
