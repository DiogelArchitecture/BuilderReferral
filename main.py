#!/usr/bin/env python3
"""Builder Referral System — CLI entry point."""
import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="Builder Referral System for Diogel Architecture / RePlanIt",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # research
    p_research = sub.add_parser("research", help="Research a builder from public sources")
    p_research.add_argument("builder_id", help="Builder ID from builders.json (e.g. b001)")

    # draft
    p_draft = sub.add_parser("draft", help="Generate a personalised first-contact email draft")
    p_draft.add_argument("builder_id", help="Builder ID")

    # send
    p_send = sub.add_parser("send", help="Log a send and update Zoho CRM")
    p_send.add_argument("builder_id", help="Builder ID")
    p_send.add_argument(
        "--template",
        required=True,
        choices=["first_contact", "met_in_person"],
        help="Which template was used",
    )

    # followup
    sub.add_parser("followup", help="Run due follow-ups for today")

    # status
    sub.add_parser("status", help="Print pipeline status summary")

    # add_builder
    sub.add_parser("add_builder", help="Interactively add a new builder")

    args = parser.parse_args()

    if args.command == "research":
        from commands.research import run
        run(args.builder_id)

    elif args.command == "draft":
        from commands.draft import run
        run(args.builder_id)

    elif args.command == "send":
        from commands.send import run
        run(args.builder_id, args.template)

    elif args.command == "followup":
        from commands.followup import run
        run()

    elif args.command == "status":
        from commands.status import run
        run()

    elif args.command == "add_builder":
        from commands.add_builder import run
        run()


if __name__ == "__main__":
    main()
