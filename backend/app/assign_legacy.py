"""Local operator-only migration. Never exposed to web or MCP clients."""

import argparse
from uuid import UUID

from psycopg import connect
import os
from pathlib import Path
from dotenv import load_dotenv


def assign(conn, account, handle, confirm=False):
    with conn.transaction():
        result = conn.execute(
            """SELECT s.id FROM cp_spaces s JOIN cp_members m ON m.space=s.id
            JOIN cp_users u ON u.id=m.account WHERE s.personal AND m.role='owner'
            AND u.id=%s AND u.handle=%s FOR UPDATE OF s""",
            (account, handle),
        ).fetchall()
        if len(result) != 1:
            raise ValueError("Verify the personal account ID and handle.")
        space = result[0][0]
        if conn.execute(
            """SELECT EXISTS(SELECT FROM cp_inventory WHERE space=%s)
            OR EXISTS(SELECT FROM cp_plans WHERE space=%s)""",
            (space, space),
        ).fetchone()[0]:
            raise ValueError("The destination must be empty. No data changed.")
        counts = conn.execute("""SELECT (SELECT count(*) FROM cp_inventory WHERE space IS NULL),
                                 (SELECT count(*) FROM cp_plans WHERE space IS NULL)""").fetchone()
        if confirm and any(counts):
            conn.execute(
                "UPDATE cp_inventory SET space=%s WHERE space IS NULL", (space,)
            )
            conn.execute("UPDATE cp_plans SET space=%s WHERE space IS NULL", (space,))
            conn.execute(
                "INSERT INTO cp_audit(actor,space,action) VALUES (%s,%s,'assign-legacy')",
                (account, space),
            )
        return counts


if __name__ == "__main__":
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("account", type=UUID)
    parser.add_argument("handle")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    with connect(os.environ["DATABASE_URL"]) as conn:
        counts = assign(conn, args.account, args.handle, args.confirm)
    print(
        "Assigned" if args.confirm else "Preview only",
        *counts,
        "(inventory rows, plans)",
    )
