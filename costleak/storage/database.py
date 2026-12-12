from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import json
import sqlite3

from costleak.analytics.recovery import (
    InvestigationCase,
)


CENT = Decimal("0.01")
MAX_INTEGER = 2**63 - 1


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat()


def to_minor_units(amount):

    if not isinstance(amount, Decimal):
        raise TypeError("Amount must be Decimal.")

    if not amount.is_finite() or amount < 0:
        raise ValueError("Invalid financial amount.")

    scaled = amount * 100

    if scaled != scaled.to_integral_value():
        raise ValueError(
            "Amount exceeds two decimal places."
        )

    if scaled > MAX_INTEGER:
        raise OverflowError(
            "Amount exceeds SQLite integer range."
        )

    return int(scaled)


def from_minor_units(amount):

    return (
        Decimal(amount) / 100
    ).quantize(CENT)


SCHEMA = """
CREATE TABLE IF NOT EXISTS datasets (
    dataset_hash TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS investigation_cases (
    case_id TEXT PRIMARY KEY,

    dataset_hash TEXT NOT NULL
        REFERENCES datasets(dataset_hash),

    case_type TEXT NOT NULL
        CHECK(case_type IN (
            'historical', 'prospective'
        )),

    entity_ids TEXT NOT NULL,

    currency TEXT NOT NULL
        CHECK(length(currency) = 3),

    estimated_minor INTEGER NOT NULL
        CHECK(estimated_minor >= 0),

    confirmed_minor INTEGER NOT NULL DEFAULT 0
        CHECK(confirmed_minor >= 0),

    recovered_minor INTEGER NOT NULL DEFAULT 0
        CHECK(recovered_minor >= 0),

    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN (
            'pending',
            'under_review',
            'confirmed',
            'rejected',
            'resolved'
        )),

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL,

    CHECK(recovered_minor <= confirmed_minor),

    CHECK(
        case_type = 'historical'
        OR recovered_minor = 0
    ),

    UNIQUE(
        dataset_hash,
        case_type,
        currency,
        entity_ids
    )
);

CREATE TABLE IF NOT EXISTS case_findings (
    case_id TEXT NOT NULL
        REFERENCES investigation_cases(case_id),

    finding_id TEXT NOT NULL,

    PRIMARY KEY(case_id, finding_id)
);

CREATE TABLE IF NOT EXISTS case_evidence (
    case_id TEXT NOT NULL
        REFERENCES investigation_cases(case_id),

    evidence_hash TEXT NOT NULL,

    PRIMARY KEY(case_id, evidence_hash)
);

CREATE INDEX IF NOT EXISTS idx_cases_status
ON investigation_cases(status);

CREATE INDEX IF NOT EXISTS idx_cases_dataset
ON investigation_cases(dataset_hash);

CREATE INDEX IF NOT EXISTS idx_cases_currency
ON investigation_cases(currency);

CREATE INDEX IF NOT EXISTS idx_findings_id
ON case_findings(finding_id);
"""


class InvestigationDatabase:

    def __init__(self, path):

        self.path = Path(path)

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with self.connection() as conn:

            conn.execute(
                "PRAGMA journal_mode = WAL"
            )

            conn.executescript(SCHEMA)

    @contextmanager
    def connection(self):

        conn = sqlite3.connect(
            self.path,
            timeout=10,
        )

        conn.row_factory = sqlite3.Row

        try:

            conn.execute(
                "PRAGMA foreign_keys = ON"
            )

            conn.execute(
                "PRAGMA busy_timeout = 10000"
            )

            yield conn

            conn.commit()

        except Exception:

            conn.rollback()

            raise

        finally:

            conn.close()

    def import_cases(self, cases):

        inserted = 0

        existing = 0

        with self.connection() as conn:

            conn.execute("BEGIN IMMEDIATE")

            for case in cases:

                if not isinstance(
                    case, InvestigationCase
                ):
                    raise TypeError(
                        "Invalid investigation case."
                    )

                now = utc_now()

                conn.execute(
                    """
                    INSERT INTO datasets (
                        dataset_hash,
                        dataset_id,
                        created_at
                    )
                    VALUES (?, ?, ?)
                    ON CONFLICT(dataset_hash)
                    DO NOTHING
                    """,
                    (
                        case.dataset_hash,
                        case.dataset_id,
                        now,
                    ),
                )

                dataset = conn.execute(
                    """
                    SELECT dataset_id
                    FROM datasets
                    WHERE dataset_hash = ?
                    """,
                    (case.dataset_hash,),
                ).fetchone()

                if dataset["dataset_id"] != case.dataset_id:

                    raise ValueError(
                        "Dataset identity conflict."
                    )

                entities = json.dumps(
                    sorted(case.entity_ids),
                    separators=(",", ":"),
                    ensure_ascii=False,
                )

                amount = to_minor_units(
                    case.estimated_exposure
                )

                current = conn.execute(
                    """
                    SELECT *
                    FROM investigation_cases
                    WHERE case_id = ?
                    """,
                    (case.case_id,),
                ).fetchone()

                if current is not None:

                    expected = (
                        case.dataset_hash,
                        case.case_type.value,
                        entities,
                        case.currency,
                        amount,
                    )

                    actual = (
                        current["dataset_hash"],
                        current["case_type"],
                        current["entity_ids"],
                        current["currency"],
                        current["estimated_minor"],
                    )

                    if actual != expected:

                        raise ValueError(
                            "Existing case conflict."
                        )

                    stored_findings = {
                        row["finding_id"]
                        for row in conn.execute(
                            """
                            SELECT finding_id
                            FROM case_findings
                            WHERE case_id = ?
                            """,
                            (case.case_id,),
                        )
                    }

                    stored_evidence = {
                        row["evidence_hash"]
                        for row in conn.execute(
                            """
                            SELECT evidence_hash
                            FROM case_evidence
                            WHERE case_id = ?
                            """,
                            (case.case_id,),
                        )
                    }

                    if stored_findings != set(
                        case.finding_ids
                    ):

                        raise ValueError(
                            "Existing finding conflict."
                        )

                    if stored_evidence != set(
                        case.evidence_hashes
                    ):

                        raise ValueError(
                            "Existing evidence conflict."
                        )

                    existing += 1

                    continue

                for finding_id in case.finding_ids:

                    assigned = conn.execute(
                        """
                        SELECT f.case_id
                        FROM case_findings AS f
                        JOIN investigation_cases AS c
                          ON c.case_id = f.case_id
                        WHERE f.finding_id = ?
                          AND c.dataset_hash = ?
                        """,
                        (
                            finding_id,
                            case.dataset_hash,
                        ),
                    ).fetchone()

                    if assigned is not None:

                        raise ValueError(
                            "Finding already assigned."
                        )

                conn.execute(
                    """
                    INSERT INTO investigation_cases (
                        case_id,
                        dataset_hash,
                        case_type,
                        entity_ids,
                        currency,
                        estimated_minor,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        case.case_id,
                        case.dataset_hash,
                        case.case_type.value,
                        entities,
                        case.currency,
                        amount,
                        now,
                        now,
                    ),
                )

                conn.executemany(
                    """
                    INSERT INTO case_findings (
                        case_id, finding_id
                    )
                    VALUES (?, ?)
                    """,
                    [
                        (case.case_id, finding_id)
                        for finding_id in case.finding_ids
                    ],
                )

                conn.executemany(
                    """
                    INSERT INTO case_evidence (
                        case_id, evidence_hash
                    )
                    VALUES (?, ?)
                    """,
                    [
                        (case.case_id, evidence_hash)
                        for evidence_hash
                        in case.evidence_hashes
                    ],
                )

                inserted += 1

        return {
            "inserted": inserted,
            "existing": existing,
        }

    def counts(self):

        tables = (
            "datasets",
            "investigation_cases",
            "case_findings",
            "case_evidence",
        )

        with self.connection() as conn:

            return {
                table: conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

                for table in tables
            }

    def get_case(self, case_id):

        with self.connection() as conn:

            row = conn.execute(
                """
                SELECT *
                FROM investigation_cases
                WHERE case_id = ?
                """,
                (case_id,),
            ).fetchone()

            if row is None:

                return None

            result = dict(row)

            result["entity_ids"] = json.loads(
                result["entity_ids"]
            )

            for name in (
                "estimated",
                "confirmed",
                "recovered",
            ):

                result[f"{name}_amount"] = (
                    from_minor_units(
                        result.pop(f"{name}_minor")
                    )
                )

            return result

    def verify_integrity(self):

        with self.connection() as conn:

            integrity = conn.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            foreign_keys = conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            return (
                [row[0] for row in integrity] == ["ok"]
                and not foreign_keys
            )
