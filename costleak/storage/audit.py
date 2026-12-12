import json

from costleak.analytics.evidence import (
    fingerprint,
    canonical_json,
)


GENESIS_HASH = "0" * 64

SOURCE_TABLES = {
    "review": ("review_events", "event_id"),
    "recovery": ("recovery_events", "recovery_id"),
}


AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_events (
    sequence INTEGER PRIMARY KEY,

    event_type TEXT NOT NULL
        CHECK(event_type IN ('review', 'recovery')),

    source_id INTEGER NOT NULL,

    case_id TEXT NOT NULL
        REFERENCES investigation_cases(case_id),

    payload_json TEXT NOT NULL,

    previous_hash TEXT NOT NULL,

    event_hash TEXT NOT NULL UNIQUE,

    UNIQUE(event_type, source_id)
);

CREATE INDEX IF NOT EXISTS idx_audit_case
ON audit_events(case_id, sequence);
"""


def initialize_audit(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_events (
            sequence INTEGER PRIMARY KEY,
            event_type TEXT NOT NULL
                CHECK(event_type IN ('review', 'recovery')),
            source_id INTEGER NOT NULL,
            case_id TEXT NOT NULL
                REFERENCES investigation_cases(case_id),
            payload_json TEXT NOT NULL,
            previous_hash TEXT NOT NULL,
            event_hash TEXT NOT NULL UNIQUE,
            UNIQUE(event_type, source_id)
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_audit_case
        ON audit_events(case_id, sequence)
    """)


def source_payload(conn, event_type, source_id):

    table, primary_key = SOURCE_TABLES[event_type]

    row = conn.execute(
        f"""
        SELECT *
        FROM {table}
        WHERE {primary_key} = ?
        """,
        (source_id,),
    ).fetchone()

    if row is None:
        raise ValueError("Missing audit source event.")

    return dict(row)


def append_event(conn, event_type, source_id):

    if not conn.in_transaction:
        raise RuntimeError(
            "Audit writes require an active transaction."
        )

    payload = source_payload(
        conn, event_type, source_id
    )

    last = conn.execute("""
        SELECT sequence, event_hash
        FROM audit_events
        ORDER BY sequence DESC
        LIMIT 1
    """).fetchone()

    sequence = last["sequence"] + 1 if last else 1

    previous_hash = (
        last["event_hash"]
        if last else GENESIS_HASH
    )

    body = {
        "sequence": sequence,
        "event_type": event_type,
        "source_id": source_id,
        "case_id": payload["case_id"],
        "payload": payload,
        "previous_hash": previous_hash,
    }

    event_hash = fingerprint(body)

    conn.execute("""
        INSERT INTO audit_events (
            sequence,
            event_type,
            source_id,
            case_id,
            payload_json,
            previous_hash,
            event_hash
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        sequence,
        event_type,
        source_id,
        payload["case_id"],
        canonical_json(payload),
        previous_hash,
        event_hash,
    ))

    return event_hash


class AuditService:

    def __init__(self, database):

        self.database = database

        with database.connection() as conn:
            initialize_audit(conn)

    def history(self, case_id=None):

        with self.database.connection() as conn:

            if case_id is None:

                rows = conn.execute("""
                    SELECT *
                    FROM audit_events
                    ORDER BY sequence
                """).fetchall()

            else:

                rows = conn.execute("""
                    SELECT *
                    FROM audit_events
                    WHERE case_id = ?
                    ORDER BY sequence
                """, (case_id,)).fetchall()

            events = []

            for row in rows:

                event = dict(row)

                event["payload"] = json.loads(
                    event.pop("payload_json")
                )

                events.append(event)

            return events

    def checkpoint(self):

        with self.database.connection() as conn:

            row = conn.execute("""
                SELECT sequence, event_hash
                FROM audit_events
                ORDER BY sequence DESC
                LIMIT 1
            """).fetchone()

            return {
                "event_count": (
                    row["sequence"] if row else 0
                ),
                "head_hash": (
                    row["event_hash"]
                    if row else GENESIS_HASH
                ),
            }

    def verify(self, trusted_checkpoint=None):

        with self.database.connection() as conn:

            conn.execute("BEGIN")

            rows = conn.execute("""
                SELECT *
                FROM audit_events
                ORDER BY sequence
            """).fetchall()

            previous_hash = GENESIS_HASH

            observed_sources = set()

            for expected_sequence, row in enumerate(
                rows, start=1
            ):

                event = dict(row)

                if event["sequence"] != expected_sequence:
                    return False

                if event["previous_hash"] != previous_hash:
                    return False

                stored_hash = event.pop("event_hash")

                try:

                    event["payload"] = json.loads(
                        event.pop("payload_json")
                    )

                    source = source_payload(
                        conn,
                        event["event_type"],
                        event["source_id"],
                    )

                    if event["payload"] != source:
                        return False

                    if event["case_id"] != source["case_id"]:
                        return False

                    if fingerprint(event) != stored_hash:
                        return False

                except (ValueError, TypeError, KeyError):
                    return False

                source_key = (
                    event["event_type"],
                    event["source_id"],
                )

                if source_key in observed_sources:
                    return False

                observed_sources.add(source_key)

                previous_hash = stored_hash

            expected_sources = set()

            for event_type, (
                table, primary_key
            ) in SOURCE_TABLES.items():

                exists = conn.execute("""
                    SELECT 1
                    FROM sqlite_master
                    WHERE type = 'table'
                      AND name = ?
                """, (table,)).fetchone()

                if exists:

                    for row in conn.execute(
                        f"SELECT {primary_key} FROM {table}"
                    ):

                        expected_sources.add(
                            (event_type, row[0])
                        )

            if observed_sources != expected_sources:
                return False

            if trusted_checkpoint is not None:

                count = trusted_checkpoint["event_count"]

                if type(count) is not int:
                    return False

                if count < 0 or count > len(rows):
                    return False

                anchored_hash = (
                    GENESIS_HASH
                    if count == 0
                    else rows[count - 1]["event_hash"]
                )

                if (
                    anchored_hash
                    != trusted_checkpoint["head_hash"]
                ):
                    return False

            return True
