"""Operator commands, run on the server:

    python admin.py add-company <name>          (prints a one-time link that makes its first admin)
    python admin.py set-plan <any email in the company> <plan>
    python admin.py usage <any email in the company>
"""
import json
import os
import sys

import auth
from db import admin_db
from main import PLANS, question_numbers, usage


def org_of(conn, email: str) -> int:
    row = conn.execute("SELECT org_id FROM users WHERE email = %s", (email.lower(),)).fetchone()
    if not row:
        sys.exit(f"No account with the email {email}")
    return row[0]


def add_company(name: str) -> str:
    """Adds a company and returns the invite link for its first admin. Works while public sign-up is closed."""
    token, hashed = auth.new_token()
    with admin_db() as conn:
        org_id = conn.execute("INSERT INTO organisations (name) VALUES (%s) RETURNING id", (name,)).fetchone()[0]
        conn.execute(
            "INSERT INTO invites (token_hash, org_id, role, expires_at) "
            "VALUES (%s, %s, 'admin', now() + make_interval(days => %s))",
            (hashed, org_id, auth.INVITE_DAYS),
        )
    return f"{os.getenv('WEB_ORIGIN', 'http://localhost:3000')}/?invite={token}"


def set_plan(email: str, plan: str) -> dict:
    if plan not in PLANS:
        sys.exit(f"Unknown plan {plan}. Plans: {', '.join(PLANS)}")
    with admin_db() as conn:
        org_id = org_of(conn, email)
        conn.execute("UPDATE organisations SET plan = %s WHERE id = %s", (plan, org_id))
        return usage(conn, org_id)


if __name__ == "__main__":
    command, *args = sys.argv[1:] or ["help"]
    if command == "add-company" and len(args) == 1 and args[0].strip():
        print(add_company(args[0].strip()))
    elif command == "set-plan" and len(args) == 2:
        print(json.dumps(set_plan(*args), indent=2))
    elif command == "usage" and len(args) == 1:
        with admin_db() as conn:
            org_id = org_of(conn, args[0])
            print(json.dumps(usage(conn, org_id) | {"questions_this_month": question_numbers(conn, org_id)}, indent=2))
    else:
        sys.exit(__doc__)
