
from costleak.storage.audit import (
    initialize_audit,
    append_event,
)

from decimal import Decimal

from costleak.storage.database import (
    InvestigationDatabase,
    to_minor_units,
    from_minor_units,
    utc_now,
)

from costleak.storage.review import ReviewService


RECOVERY_SCHEMA = """
CREATE TABLE IF NOT EXISTS recovery_events (
    recovery_id INTEGER PRIMARY KEY AUTOINCREMENT,

    case_id TEXT NOT NULL
        REFERENCES investigation_cases(case_id),

    currency TEXT NOT NULL,

    recovery_reference TEXT NOT NULL
        CHECK(length(trim(recovery_reference)) > 0),

    amount_minor INTEGER NOT NULL
        CHECK(amount_minor > 0),

    reviewer TEXT NOT NULL
        CHECK(length(trim(reviewer)) > 0),

    reason TEXT NOT NULL
        CHECK(length(trim(reason)) > 0),

    created_at TEXT NOT NULL,

    UNIQUE(currency, recovery_reference)
);

CREATE INDEX IF NOT EXISTS idx_recovery_case
ON recovery_events(case_id, recovery_id);
"""


class RecoveryService:

    def __init__(
        self,
        database: InvestigationDatabase,
    ):

        self.database = database

        ReviewService(database)

        with database.connection() as conn:

            conn.executescript(RECOVERY_SCHEMA)
            initialize_audit(conn)

    def record_recovery(
        self,
        case_id,
        amount: Decimal,
        recovery_reference,
        reviewer,
        reason,
    ):

        validate = ReviewService._validate_text

        recovery_reference = validate(
            recovery_reference,
            "Recovery reference",
        )

        reviewer = validate(
            reviewer,
            "Reviewer",
        )

        reason = validate(
            reason,
            "Reason",
        )

        amount_minor = to_minor_units(amount)

        if amount_minor <= 0:

            raise ValueError(
                "Recovery amount must be positive."
            )

        with self.database.connection() as conn:

            conn.execute("BEGIN IMMEDIATE")

            row = conn.execute(
                """
                SELECT *
                FROM investigation_cases
                WHERE case_id = ?
                """,
                (case_id,),
            ).fetchone()

            if row is None:

                raise KeyError(
                    "Investigation case not found."
                )

            if row["case_type"] != "historical":

                raise ValueError(
                    "Prospective opportunities cannot "
                    "be recorded as recovered funds."
                )

            duplicate = conn.execute(
                """
                SELECT recovery_id
                FROM recovery_events
                WHERE currency = ?
                  AND recovery_reference = ?
                """,
                (
                    row["currency"],
                    recovery_reference,
                ),
            ).fetchone()

            if duplicate is not None:

                raise ValueError(
                    "Recovery reference already recorded."
                )

            if row["status"] != "confirmed":

                raise ValueError(
                    "Only confirmed cases accept recoveries."
                )

            previous_recovered = row["recovered_minor"]

            confirmed = row["confirmed_minor"]

            outstanding = (
                confirmed - previous_recovered
            )

            if amount_minor > outstanding:

                raise ValueError(
                    "Recovery exceeds outstanding balance."
                )

            new_recovered = (
                previous_recovered + amount_minor
            )

            new_status = (
                "resolved"
                if new_recovered == confirmed
                else "confirmed"
            )

            now = utc_now()

            conn.execute(
                """
                INSERT INTO recovery_events (
                    case_id,
                    currency,
                    recovery_reference,
                    amount_minor,
                    reviewer,
                    reason,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    row["currency"],
                    recovery_reference,
                    amount_minor,
                    reviewer,
                    reason,
                    now,
                ),
            )

            source_id = conn.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

            append_event(conn, "recovery", source_id)

            conn.execute(
                """
                UPDATE investigation_cases
                SET recovered_minor = ?,
                    status = ?,
                    updated_at = ?
                WHERE case_id = ?
                """,
                (
                    new_recovered,
                    new_status,
                    now,
                    case_id,
                ),
            )

            if new_status == "resolved":

                conn.execute(
                    """
                    INSERT INTO review_events (
                        case_id,
                        previous_status,
                        new_status,
                        reviewer,
                        reason,
                        previous_confirmed_minor,
                        new_confirmed_minor,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        case_id,
                        "confirmed",
                        "resolved",
                        reviewer,
                        "Full recovery recorded: "
                        + recovery_reference,
                        confirmed,
                        confirmed,
                        now,
                    ),
                )

                source_id = conn.execute(
                    "SELECT last_insert_rowid()"
                ).fetchone()[0]

                append_event(conn, "review", source_id)

        return self.balance(case_id)

    def balance(self, case_id):

        case = self.database.get_case(case_id)

        if case is None:

            raise KeyError(
                "Investigation case not found."
            )

        confirmed = case["confirmed_amount"]

        recovered = case["recovered_amount"]

        outstanding = confirmed - recovered

        recovery_rate = None

        if confirmed > 0:

            recovery_rate = (
                recovered / confirmed * 100
            ).quantize(Decimal("0.01"))

        return {
            "case_id": case_id,
            "case_type": case["case_type"],
            "currency": case["currency"],
            "status": case["status"],
            "estimated_amount": case["estimated_amount"],
            "confirmed_amount": confirmed,
            "recovered_amount": recovered,
            "outstanding_amount": outstanding,
            "recovery_rate_pct": recovery_rate,
        }

    def history(self, case_id):

        with self.database.connection() as conn:

            rows = conn.execute(
                """
                SELECT *
                FROM recovery_events
                WHERE case_id = ?
                ORDER BY recovery_id
                """,
                (case_id,),
            ).fetchall()

            results = []

            for row in rows:

                item = dict(row)

                item["amount"] = from_minor_units(
                    item.pop("amount_minor")
                )

                results.append(item)

            return results

    def summary(self):

        with self.database.connection() as conn:

            rows = conn.execute(
                """
                SELECT
                    dataset_hash,
                    currency,
                    COUNT(*) AS cases,
                    SUM(estimated_minor) AS estimated,
                    SUM(confirmed_minor) AS confirmed,
                    SUM(recovered_minor) AS recovered
                FROM investigation_cases
                WHERE case_type = 'historical'
                GROUP BY dataset_hash, currency
                ORDER BY dataset_hash, currency
                """
            ).fetchall()

            results = []

            for row in rows:

                item = dict(row)

                for key in (
                    "estimated",
                    "confirmed",
                    "recovered",
                ):

                    item[f"{key}_amount"] = (
                        from_minor_units(
                            item.pop(key)
                        )
                    )

                confirmed = item["confirmed_amount"]

                recovered = item["recovered_amount"]

                item["outstanding_amount"] = (
                    confirmed - recovered
                )

                item["recovery_rate_pct"] = (
                    (recovered / confirmed * 100)
                    .quantize(Decimal("0.01"))
                    if confirmed > 0
                    else None
                )

                results.append(item)

            return results

    def verify_balances(self):

        with self.database.connection() as conn:

            invalid = conn.execute(
                """
                SELECT c.case_id
                FROM investigation_cases AS c
                LEFT JOIN recovery_events AS r
                  ON c.case_id = r.case_id
                GROUP BY c.case_id
                HAVING
                    c.recovered_minor
                    != COALESCE(SUM(r.amount_minor), 0)
                    OR c.recovered_minor > c.confirmed_minor
                    OR (
                        c.case_type = 'prospective'
                        AND COUNT(r.recovery_id) > 0
                    )
                    OR (
                        c.status = 'resolved'
                        AND (
                            c.confirmed_minor <= 0
                            OR c.recovered_minor
                               != c.confirmed_minor
                        )
                    )
                    OR (
                        c.recovered_minor > 0
                        AND c.status NOT IN (
                            'confirmed', 'resolved'
                        )
                    )
                    OR (
                        c.status = 'confirmed'
                        AND c.confirmed_minor > 0
                        AND c.recovered_minor
                            = c.confirmed_minor
                    )
                    OR SUM(
                        CASE
                            WHEN r.currency != c.currency
                            THEN 1 ELSE 0
                        END
                    ) > 0
                """
            ).fetchall()

            return not invalid
