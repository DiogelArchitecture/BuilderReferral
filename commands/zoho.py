"""Zoho CRM helpers: token refresh and API calls."""
import os
import requests
from datetime import date


def refresh_access_token() -> str:
    resp = requests.post(
        "https://accounts.zoho.eu/oauth/v2/token",
        params={
            "refresh_token": os.environ["ZOHO_REFRESH_TOKEN"],
            "client_id": os.environ["ZOHO_CLIENT_ID"],
            "client_secret": os.environ["ZOHO_CLIENT_SECRET"],
            "grant_type": "refresh_token",
        },
    )
    resp.raise_for_status()
    data = resp.json()
    if "access_token" not in data:
        raise RuntimeError(f"Token refresh failed: {data}")
    return data["access_token"]


def _headers(token: str) -> dict:
    return {"Authorization": f"Zoho-oauthtoken {token}"}


def _base() -> str:
    return "https://www.zohoapis.eu/crm/v2"


def upsert_contact(token: str, fields: dict) -> str:
    """Create or update a Contact. Returns the CRM record ID."""
    url = f"{_base()}/Contacts/upsert"
    payload = {"data": [fields], "duplicate_check_fields": ["Email"]}
    resp = requests.post(url, json=payload, headers=_headers(token))
    resp.raise_for_status()
    result = resp.json()["data"][0]
    if result.get("status") not in ("success", "UPDATED", "ADDED"):
        raise RuntimeError(f"Zoho upsert failed: {result}")
    return result["details"]["id"]


def add_tag(token: str, record_id: str, tag: str) -> None:
    url = f"{_base()}/Contacts/{record_id}/actions/add_tags"
    resp = requests.post(url, json={"tags": [tag]}, headers=_headers(token))
    resp.raise_for_status()


def create_task(token: str, subject: str, due_date: date, contact_id: str, description: str) -> str:
    url = f"{_base()}/Tasks"
    payload = {
        "data": [
            {
                "Subject": subject,
                "Due_Date": due_date.isoformat(),
                "Status": "Not Started",
                "What_Id": {"id": contact_id, "module": "Contacts"},
                "Description": f"Builder Referral System\n\n{description}",
            }
        ]
    }
    resp = requests.post(url, json=payload, headers=_headers(token))
    resp.raise_for_status()
    result = resp.json()["data"][0]
    return result["details"]["id"]


def mark_task_done(token: str, task_id: str) -> None:
    url = f"{_base()}/Tasks/{task_id}"
    resp = requests.put(url, json={"data": [{"id": task_id, "Status": "Completed"}]}, headers=_headers(token))
    resp.raise_for_status()


def search_contacts(token: str, tag: str) -> list:
    """Return all Contacts with the given tag."""
    url = f"{_base()}/Contacts/search"
    resp = requests.get(url, params={"criteria": f"Tag:equals:{tag}"}, headers=_headers(token))
    if resp.status_code == 204:
        return []
    resp.raise_for_status()
    return resp.json().get("data", [])


def get_contact(token: str, record_id: str) -> dict:
    url = f"{_base()}/Contacts/{record_id}"
    resp = requests.get(url, headers=_headers(token))
    resp.raise_for_status()
    return resp.json()["data"][0]


def update_contact(token: str, record_id: str, fields: dict) -> None:
    url = f"{_base()}/Contacts/{record_id}"
    resp = requests.put(url, json={"data": [{**fields, "id": record_id}]}, headers=_headers(token))
    resp.raise_for_status()
