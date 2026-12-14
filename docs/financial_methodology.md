# CostLeak Financial Methodology

## Objective

Identify avoidable organizational expenditure
without treating employee reductions as a
cost-saving mechanism.

## Financial Detection Rules

### CL-001: Duplicate Payments

Identifies potential duplicate payments using
supplier, invoice, amount and currency matching.

Exposure is the amount of the candidate
duplicate payment.

### CL-002: Supplier Overpayments

Compares observed unit prices against internal
median price benchmarks.

Estimated exposure:

Quantity x (Observed Price - Benchmark Price)

Internal benchmarks are not independently
verified market prices.

### CL-003: Quantity Anomalies

Uses median absolute deviation and interquartile
range methods to identify abnormal quantities.

Estimated exposure:

Excess Quantity x Observed Unit Price

Abnormal purchasing does not necessarily
indicate financial waste.

### CL-004: Recurring Expense Redundancy

Identifies potentially overlapping recurring
subscriptions and expenses.

Annualized exposure is a prospective review
opportunity, not historical recovered money.

Billing tolerance is compared with the exact series median,
including half cents. Displayed monthly amounts round to the
nearest cent with ties to even; annualized amounts use twelve
times the unrounded median. Annualized estimates may therefore
differ from twelve times the displayed monthly estimate.

## Financial Reconciliation

When price and quantity anomalies affect the
same transaction, the combined exposure is:

(Actual Quantity x Actual Price)
-
(Reference Quantity x Reference Price)

Duplicate payment exposure takes precedence
when applicable.

This reduces overlapping financial estimates.

## Financial Metrics

Estimated exposure:
Algorithmically identified financial opportunity.

Confirmed amount:
Amount accepted through documented human review.

Recovered amount:
Amount recorded through the recovery ledger.

Outstanding amount:
Confirmed amount minus recovered amount.

Recovery rate:
Recovered amount divided by confirmed amount,
multiplied by 100.

Prospective exposure:
Potential future expenditure reduction.

## Financial Precision

Financial calculations use Decimal arithmetic.
SQLite stores monetary values as integer
minor units.

The current storage implementation supports
two-decimal monetary precision.

Currencies are reported separately without
automatic foreign exchange conversion.

## Human Oversight

CostLeak findings are investigation candidates,
not automatic accusations of fraud.

Reviewers must validate business context,
contracts, invoices and supporting documents.

## Evidence and Audit

Findings are linked to source transactions,
detector evidence and reconciliation records.

SHA-256 fingerprints support evidence integrity
verification.

Review and recovery events are linked through
an audit hash chain.

Independent trusted checkpoints are necessary
to detect coordinated historical rewriting.

## Responsible Use

CostLeak is designed to support financial
analysts and decision-makers.

It does not independently authorize payments,
recover funds, terminate employees or cancel
supplier contracts.

All synthetic benchmark results must be clearly
identified as simulated.
