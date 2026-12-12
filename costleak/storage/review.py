
from costleak.storage.audit import (
    initialize_audit,
    append_event,
)

from decimal import Decimal

from costleak.analytics.recovery import CaseStatus

from costleak.storage.database import (
    InvestigationDatabase,
    to_minor_units,
    from_minor_units,
    utc_now,
)


REVIEW_SCHEMA = """
CREATE TABLE IF NOT EXISTS review_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,

    case_id TEXT NOT NULL
        REFERENCES investigation_cases(case_id),

    previous_status TEXT NOT NULL,

    new_status TEXT NOT NULL,

    reviewer TEXT NOT NULL
        CHECK(length(trim(reviewer)) > 0),

    reason TEXT NOT NULL
        CHECK(length(trim(reason)) > 0),

    previous_confirmed_minor INTEGER NOT NULL
        CHECK(previous_confirmed_minor >= 0),

    new_confirmed_minor INTEGER NOT NULL
        CHECK(new_confirmed_minor >= 0),

    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_review_case
ON review_events(case_id, event_id);
"""


class ReviewService:

    ALLOWED_TRANSITIONS = {
        CaseStatus.PENDING: {
            CaseStatus.UNDER_REVIEW,
        },

        CaseStatus.UNDER_REVIEW: {
            CaseStatus.CONFIRMED,
            CaseStatus.REJECTED,
        },

        CaseStatus.CONFIRMED: set(),

        CaseStatus.REJECTED: set(),

        CaseStatus.RESOLVED: set(),
    }

    def __init__(
        self,
        database: InvestigationDatabase,
    ):

        self.database = database

        with database.connection() as conn:

            conn.executescript(REVIEW_SCHEMA)
            initialize_audit(conn)

    @staticmethod
    def _validate_text(value, field):

        if not isinstance(value, str):

            raise TypeError(
                f"{field} must be a string."
            )

        value = value.strip()

        if not value:

            raise ValueError(
                f"{field} is required."
            )

        return value

    def transition(
        self,
        case_id,
        new_status,
        reviewer,
        reason,
        confirmed_amount=None,
    ):

        reviewer = self._validate_text(
            reviewer, "Reviewer"
        )

        reason = self._validate_text(
            reason, "Reason"
        )

        new_status = CaseStatus(new_status)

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

            previous = CaseStatus(
                row["status"]
            )

            if new_status not in (
                self.ALLOWED_TRANSITIONS[previous]
            ):

                raise ValueError(
                    f"Invalid transition: "
                    f"{previous.value} -> "
                    f"{new_status.value}"
                )

            previous_confirmed = (
                row["confirmed_minor"]
            )

            new_confirmed = previous_confirmed

            if new_status == CaseStatus.CONFIRMED:

                if confirmed_amount is None:

                    raise ValueError(
                        "Confirmed amount is required."
                    )

                new_confirmed = to_minor_units(
                    confirmed_amount
                )

                if new_confirmed <= 0:

                    raise ValueError(
                        "Confirmed amount must be positive."
                    )

                if new_confirmed > row["estimated_minor"]:

                    raise ValueError(
                        "Confirmed amount exceeds estimate. "
                        "Reassessment is required."
                    )

            elif confirmed_amount is not None:

                raise ValueError(
                    "Confirmed amount is only permitted "
                    "during confirmation."
                )

            if new_status == CaseStatus.REJECTED:

                new_confirmed = 0

            now = utc_now()

            conn.execute(
                """
                UPDATE investigation_cases
                SET status = ?,
                    confirmed_minor = ?,
                    updated_at = ?
                WHERE case_id = ?
                """,
                (
                    new_status.value,
                    new_confirmed,
                    now,
                    case_id,
                ),
            )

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
                    previous.value,
                    new_status.value,
                    reviewer,
                    reason,
                    previous_confirmed,
                    new_confirmed,
                    now,
                ),
            )

            source_id = conn.execute(
                "SELECT last_insert_rowid()"
            ).fetchone()[0]

            append_event(conn, "review", source_id)

        return self.database.get_case(case_id)

    def start_review(
        self,
        case_id,
        reviewer,
        reason,
    ):

        return self.transition(
            case_id,
            CaseStatus.UNDER_REVIEW,
            reviewer,
            reason,
        )

    def confirm(
        self,
        case_id,
        reviewer,
        reason,
        confirmed_amount: Decimal,
    ):

        return self.transition(
            case_id,
            CaseStatus.CONFIRMED,
            reviewer,
            reason,
            confirmed_amount,
        )

    def reject(
        self,
        case_id,
        reviewer,
        reason,
    ):

        return self.transition(
            case_id,
            CaseStatus.REJECTED,
            reviewer,
            reason,
        )

    def history(self, case_id):

        with self.database.connection() as conn:

            rows = conn.execute(
                """
                SELECT *
                FROM review_events
                WHERE case_id = ?
                ORDER BY event_id
                """,
                (case_id,),
            ).fetchall()

            events = []

            for row in rows:

                event = dict(row)

                for prefix in (
                    "previous",
                    "new",
                ):

                    key = (
                        f"{prefix}_confirmed_minor"
                    )

                    event[
                        f"{prefix}_confirmed_amount"
                    ] = from_minor_units(
                        event.pop(key)
                    )

                events.append(event)

            return events

    def summary(self):

        with self.database.connection() as conn:

            rows = conn.execute(
                """
                SELECT
                    dataset_hash,
                    currency,
                    case_type,
                    status,
                    COUNT(*) AS cases,
                    SUM(estimated_minor) AS estimated,
                    SUM(confirmed_minor) AS confirmed,
                    SUM(recovered_minor) AS recovered
                FROM investigation_cases
                GROUP BY
                    dataset_hash,
                    currency,
                    case_type,
                    status
                ORDER BY
                    dataset_hash,
                    currency,
                    case_type,
                    status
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

                results.append(item)

            return results
