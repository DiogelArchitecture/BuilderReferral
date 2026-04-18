# Follow-up schedule (days after first contact)
FOLLOWUP_1_DAYS = 10
FOLLOWUP_2_DAYS = 28

# Max automated follow-ups before marking as "no response — pause"
MAX_FOLLOWUPS = 2

# Relationship stages (used as Zoho CRM tags)
STAGES = [
    "not_contacted",
    "first_contact_sent",
    "followup_1_sent",
    "followup_2_sent",
    "responded",
    "meeting_booked",
    "met",
    "active_partner",
    "no_response_paused",
    "not_a_fit",
]

# Zoho CRM module to store builder records
ZOHO_MODULE = "Contacts"
ZOHO_PARTNER_TAG = "Builder Partner"

# Geography labels for personalisation
GEOGRAPHY_LABELS = {
    "LL": "North Wales and Anglesey",
    "CH": "the Wirral",
    "MK": "Milton Keynes",
    "LU": "Luton",
}
