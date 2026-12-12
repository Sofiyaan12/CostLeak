from pathlib import Path

import streamlit as st

from costleak.dashboard.services.analysis import (
    DashboardAnalysisService,
)

from costleak.dashboard.services.uploads import (
    analyze_upload,
)


st.set_page_config(
    page_title="CostLeak | Financial Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


ROOT = Path(__file__).resolve().parent

DEMO_DATASET = (
    ROOT
    / "data"
    / "synthetic"
    / "integrated_transactions.csv"
)


if "result" not in st.session_state:

    st.session_state.result = None

if "dataset_name" not in st.session_state:

    st.session_state.dataset_name = None

if "is_demo" not in st.session_state:

    st.session_state.is_demo = False


with st.sidebar:

    st.title("CostLeak")

    st.caption("Financial Intelligence Engine")

    st.divider()

    st.subheader("Data source")

    source = st.radio(
        "Select dataset",
        [
            "Synthetic demonstration",
            "Upload transactions",
        ],
    )

    uploaded = None

    if source == "Upload transactions":

        uploaded = st.file_uploader(
            "Upload financial transactions",
            type=["csv", "xlsx", "parquet"],
        )

        st.caption("Maximum file size: 25 MB")

    run = st.button(
        "Run financial analysis",
        type="primary",
        use_container_width=True,
    )

    clear = st.button(
        "Clear analysis",
        use_container_width=True,
    )

    st.divider()

    st.caption("Local processing")
    st.caption("No paid APIs")
    st.caption("Human verification required")


if clear:

    st.session_state.result = None

    st.session_state.dataset_name = None

    st.session_state.is_demo = False


if run:

    st.session_state.result = None

    st.session_state.dataset_name = None

    st.session_state.is_demo = False

    try:

        with st.spinner(
            "Analyzing financial transactions..."
        ):

            if source == "Synthetic demonstration":

                result = (
                    DashboardAnalysisService()
                    .analyze_file(
                        DEMO_DATASET,
                        "costleak-integrated-2025",
                    )
                )

                name = DEMO_DATASET.name

                is_demo = True

            else:

                if uploaded is None:

                    raise ValueError(
                        "Please upload a transaction file."
                    )

                result = analyze_upload(
                    uploaded.name,
                    uploaded.getvalue(),
                )

                name = uploaded.name

                is_demo = False

            st.session_state.result = result

            st.session_state.dataset_name = name

            st.session_state.is_demo = is_demo

    except Exception as exc:

        st.error(
            f"Analysis could not be completed: "
            f"{type(exc).__name__}. "
            "Check the dataset format and data quality."
        )


st.title("CostLeak")

st.caption(
    "Identify financial waste. "
    "Protect business resources. "
    "Support human decisions."
)

st.divider()

result = st.session_state.result


if result is None:

    st.info(
        "Select a dataset and run financial analysis "
        "to begin."
    )

    st.subheader("Supported detection engines")

    st.markdown("""
- Duplicate payments
- Supplier overpayments
- Statistical quantity anomalies
- Recurring expense redundancy
""")

    st.stop()


if st.session_state.is_demo:

    st.warning(
        "SYNTHETIC DEMONSTRATION — "
        "Financial exposure does not represent "
        "actual recovered funds."
    )

else:

    st.info(
        "Uploaded dataset — Findings require "
        "independent human verification."
    )


st.subheader("Analysis overview")

st.caption(
    f"Dataset: {st.session_state.dataset_name}"
)


a, b, c, d = st.columns(4)

a.metric(
    "Transactions",
    f"{result.transactions.height:,}",
)

b.metric(
    "Financial findings",
    f"{len(result.analysis.findings):,}",
)

c.metric(
    "Investigation cases",
    f"{len(result.cases):,}",
)

d.metric(
    "Analysis time",
    f"{result.execution_time:.3f}s",
)


st.divider()

st.subheader("Financial exposure")


for kpi in result.financial.kpis:

    st.markdown(f"#### Currency: {kpi.currency}")

    a, b, c = st.columns(3)

    a.metric(
        "Total paid expenditure",
        f"{kpi.total_paid_spend:,.2f}",
    )

    b.metric(
        "Estimated historical exposure",
        f"{kpi.reconciled_exposure:,.2f}",
    )

    c.metric(
        "Exposure rate",
        (
            f"{kpi.exposure_rate_pct:.2f}%"
            if kpi.exposure_rate_pct is not None
            else "N/A"
        ),
    )

    a, b, c = st.columns(3)

    a.metric(
        "Overlap adjustment",
        f"{kpi.overlap_adjustment:,.2f}",
    )

    b.metric(
        "Prospective annualized exposure",
        f"{kpi.annualized_review_exposure:,.2f}",
    )

    c.metric(
        "Affected transactions",
        f"{kpi.affected_transactions:,}",
    )


st.divider()

st.subheader("Evidence integrity")

a, b = st.columns(2)

a.metric(
    "Evidence records",
    len(result.evidence.records),
)

b.metric(
    "Integrity verification",
    "Passed" if result.evidence.verify() else "Failed",
)

with st.expander("Dataset fingerprint"):

    st.code(result.evidence.dataset_hash)

with st.expander("Evidence registry fingerprint"):

    st.code(result.evidence.registry_hash)


st.divider()

st.subheader("Transaction preview")

st.dataframe(
    result.transactions.head(100),
    use_container_width=True,
    hide_index=True,
)

st.caption(
    "Showing the first 100 standardized transactions."
)

st.divider()

st.caption(
    "CostLeak | Local financial intelligence | "
    "Development preview"
)
