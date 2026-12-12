from dataclasses import dataclass
from functools import cached_property
from decimal import Decimal
from enum import Enum
import hashlib
import json


class RuleID(str, Enum):

    DUPLICATE_PAYMENT = "CL-001"
    SUPPLIER_OVERPAYMENT = "CL-002"
    QUANTITY_ANOMALY = "CL-003"
    RECURRING_REDUNDANCY = "CL-004"


class ExposureType(str, Enum):

    POTENTIAL_RECOVERY = "potential_recovery"

    ESTIMATED_OVERPAYMENT = "estimated_overpayment"

    ANOMALY_EXPOSURE = "anomaly_exposure"

    ANNUALIZED_REVIEW = "annualized_review"


class ReviewStatus(str, Enum):

    PENDING = "pending"

    UNDER_REVIEW = "under_review"

    CONFIRMED = "confirmed"

    REJECTED = "rejected"

    RESOLVED = "resolved"


RULE_EXPOSURE_MAP = {

    RuleID.DUPLICATE_PAYMENT:
        ExposureType.POTENTIAL_RECOVERY,

    RuleID.SUPPLIER_OVERPAYMENT:
        ExposureType.ESTIMATED_OVERPAYMENT,

    RuleID.QUANTITY_ANOMALY:
        ExposureType.ANOMALY_EXPOSURE,

    RuleID.RECURRING_REDUNDANCY:
        ExposureType.ANNUALIZED_REVIEW,
}


def generate_finding_id(
    dataset_id: str,
    rule_id: RuleID,
    entity_ids: tuple[str, ...],
    currency: str,
) -> str:

    payload = json.dumps(
        [
            dataset_id,
            rule_id.value,
            sorted(entity_ids),
            currency,
        ],
        separators=(",", ":"),
        ensure_ascii=False,
    )

    digest = hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()

    return f"{rule_id.value}-{digest}"


@dataclass(frozen=True)
class Finding:

    dataset_id: str

    rule_id: RuleID

    exposure_type: ExposureType

    entity_ids: tuple[str, ...]

    transaction_ids: tuple[str, ...]

    currency: str

    estimated_exposure: Decimal

    description: str

    evidence_reference: str

    review_status: ReviewStatus = ReviewStatus.PENDING

    def __post_init__(self):

        if not self.dataset_id.strip():

            raise ValueError("Dataset ID is required.")

        if not isinstance(self.rule_id, RuleID):

            raise ValueError("Invalid rule ID.")

        if self.exposure_type != RULE_EXPOSURE_MAP[self.rule_id]:

            raise ValueError(
                "Exposure type does not match rule."
            )

        if not self.entity_ids:

            raise ValueError("Entity IDs are required.")

        if not self.transaction_ids:

            raise ValueError(
                "Transaction evidence is required."
            )

        for ids in (
            self.entity_ids,
            self.transaction_ids,
        ):

            if not isinstance(ids, tuple):

                raise TypeError("IDs must be tuples.")

            if any(
                not isinstance(i, str) or not i.strip()
                for i in ids
            ):

                raise ValueError("Invalid identifier.")

            if len(ids) != len(set(ids)):

                raise ValueError("Duplicate identifiers.")

        if (
            len(self.currency) != 3
            or not self.currency.isascii()
            or not self.currency.isalpha()
            or not self.currency.isupper()
        ):

            raise ValueError("Invalid currency code.")

        if not isinstance(
            self.estimated_exposure,
            Decimal,
        ):

            raise TypeError(
                "Financial exposure must use Decimal."
            )

        if not self.estimated_exposure.is_finite():

            raise ValueError("Exposure must be finite.")

        if self.estimated_exposure < 0:

            raise ValueError(
                "Exposure cannot be negative."
            )

        if not self.description.strip():

            raise ValueError("Description is required.")

        if not self.evidence_reference.strip():

            raise ValueError(
                "Evidence reference is required."
            )

        if not isinstance(
            self.review_status,
            ReviewStatus,
        ):

            raise ValueError("Invalid review status.")

    @cached_property
    def finding_id(self) -> str:

        return generate_finding_id(
            dataset_id=self.dataset_id,
            rule_id=self.rule_id,
            entity_ids=self.entity_ids,
            currency=self.currency,
        )

    def to_dict(self) -> dict:

        return {

            "finding_id": self.finding_id,

            "dataset_id": self.dataset_id,

            "rule_id": self.rule_id.value,

            "exposure_type": self.exposure_type.value,

            "entity_ids": list(self.entity_ids),

            "transaction_ids": list(
                self.transaction_ids
            ),

            "currency": self.currency,

            "estimated_exposure": str(
                self.estimated_exposure
            ),

            "description": self.description,

            "evidence_reference":
                self.evidence_reference,

            "review_status":
                self.review_status.value,
        }
