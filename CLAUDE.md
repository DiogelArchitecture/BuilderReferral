# Builder Referral System — Diogel Architecture / RePlanIt

Manages outreach and nurture for a targeted list of local builders to establish mutual referral relationships. Researches each builder publicly, generates personalised first-contact emails, runs a timed follow-up sequence, and tracks relationship status in Zoho CRM.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in keys

python main.py research b001
python main.py draft b001
python main.py send b001 --template first_contact
python main.py followup        # run daily via cron
python main.py status
python main.py add_builder
```

## Project structure

```
builder-referral/
├── CLAUDE.md
├── .env                         # secrets — never commit
├── .env.example
├── config.py                    # tunable values
├── main.py                      # CLI entry point
├── requirements.txt
├── commands/
│   ├── zoho.py                  # Zoho CRM auth and API helpers
│   ├── research.py              # research a builder from public sources
│   ├── draft.py                 # generate personalised outreach email
│   ├── send.py                  # log send + schedule follow-ups in CRM
│   ├── followup.py              # run due follow-ups for today
│   ├── status.py                # print relationship status for all builders
│   └── add_builder.py           # add a new builder to the list
├── data/
│   └── builders.json            # master builder list (never overwritten)
├── templates/
│   ├── first_contact.txt
│   ├── followup_1.txt
│   ├── followup_2.txt
│   └── met_in_person.txt
├── research_cache/              # scraped data per builder — gitignored
└── logs/                        # activity.log and daily digests — gitignored
```

## Environment variables

See `.env.example`. Required: `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REFRESH_TOKEN`, `ANTHROPIC_API_KEY`.

## Zoho CRM custom fields

Create these in Zoho before first run (Contacts module):

| Field API name        | Type         | Notes                          |
|-----------------------|--------------|-------------------------------|
| `Partner_Stage`       | Picklist     | Values from `STAGES` in config.py |
| `First_Contact_Date`  | Date         |                               |
| `Next_Followup_Date`  | Date         |                               |
| `Partner_Geography`   | Single line  |                               |
| `Research_Profile_URL`| URL          | Link to cached research JSON  |

Tag all builder contacts with **"Builder Partner"** for easy filtering.

## Cron (daily follow-up check)

```cron
0 8 * * 1-5 cd /path/to/builder-referral && python main.py followup >> logs/cron.log 2>&1
```

## Typical weekly workflow

```bash
# Monday morning
python main.py followup          # see what's due; review digest in logs/
python main.py status            # pipeline overview

# Researching a new builder
python main.py research b006
python main.py draft b006        # review, edit in Outlook, send manually
python main.py send b006 --template first_contact

# After a meeting
python main.py send b012 --template met_in_person
```
