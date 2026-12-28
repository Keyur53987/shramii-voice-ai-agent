"""Database adapter for the synthetic, single-writer demo."""
from __future__ import annotations

import argparse
import os
from datetime import time

from psycopg import connect
from psycopg.types.json import Jsonb
from pymongo import MongoClient

from app import CAPACITY, ROOT, TECHS, known_flags, mongo_document


def prepare_fixture(fixture):
    with connect(os.environ["DATABASE_URL"]) as pg:
        pg.execute((ROOT / "schema.sql").read_text(encoding="utf-8"))
        blocked = {row[0] for row in pg.execute("SELECT id FROM customer WHERE do_not_call")}
    for visit in fixture["visits"]:
        visit["do_not_call"] |= visit["customer"] in blocked
    return fixture


def persist(date, fixture, cases, schedule):
    with connect(os.environ["DATABASE_URL"]) as pg, pg.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", (date.toordinal(),))
        customers = [
            (row["customer"], row.get("do_not_call", False))
            for row in fixture["visits"] + fixture["waitlist"]
        ]
        cur.executemany(
            """INSERT INTO customer (id, do_not_call) VALUES (%s, %s)
               ON CONFLICT (id) DO UPDATE
               SET do_not_call = customer.do_not_call OR excluded.do_not_call""", customers
        )
        cur.executemany("INSERT INTO technician VALUES (%s, %s) ON CONFLICT DO NOTHING", TECHS.items())
        cur.executemany("INSERT INTO technician_slot VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                        [(date, tech, slot) for tech, slot in sorted(CAPACITY)])
        cur.executemany("INSERT INTO visit VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING", [
            (date, v["id"], v["customer"], v["tech"], v["slot"]) for v in fixture["visits"]
        ])
        cur.executemany("INSERT INTO waitlist VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING", [
            (date, w["customer"], rank, [time.fromisoformat(slot) for slot in w["slots"]])
            for rank, w in enumerate(fixture["waitlist"], 1)
        ])
        for state in cases:
            case = state["case"]
            attempt = state["trace_id"]
            cur.execute(
                """INSERT INTO call_response (attempt_id, service_date, visit_id, raw_key, outcome)
                   VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                (attempt, date, case["visit_id"],
                 None if state["call_outcome"] == "suppressed" else case["key"], state["call_outcome"]),
            )
            if state["call_outcome"] not in {"suppressed", "no_answer"} and (
                (state.get("details") or {}).get("intent") == "opt_out" or known_flags(case["reply"])[0]
            ):
                cur.execute("UPDATE customer SET do_not_call = true WHERE id = %s", (state["visit"]["customer"],))
            cur.execute(
                """INSERT INTO mongo_outbox (attempt_id, payload)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                (attempt, Jsonb(mongo_document(date, state))),
            )
        cur.execute("DELETE FROM final_schedule WHERE service_date = %s", (date,))
        cur.executemany("INSERT INTO final_schedule VALUES (%s, %s, %s, %s, %s, %s, %s)", [
            (date, row["tech"], row["slot"], row["customer"], row["visit_id"], row["status"], row["reason"])
            for row in schedule
        ])
    flush_outbox()


def flush_outbox():
    with (
        connect(os.environ["DATABASE_URL"]) as pg,
        MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=5000) as mongo,
    ):
        records = mongo[os.getenv("MONGODB_DATABASE", "shramii")].call_records
        records.create_index([("handoff.priority", 1), ("service_date", -1)])
        pending = pg.execute(
            """SELECT attempt_id, payload FROM mongo_outbox WHERE delivered_at IS NULL
               ORDER BY attempt_id FOR UPDATE SKIP LOCKED"""
        ).fetchall()
        for attempt, payload in pending:
            records.replace_one({"_id": str(attempt)}, payload, upsert=True)
            pg.execute("UPDATE mongo_outbox SET delivered_at = now() WHERE attempt_id = %s", (attempt,))
        print(f"Delivered {len(pending)} MongoDB records.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Retry pending MongoDB deliveries.")
    cli.parse_args()
    flush_outbox()
