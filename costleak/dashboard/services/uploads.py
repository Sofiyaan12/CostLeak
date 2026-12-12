from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256

from costleak.dashboard.services.analysis import (
    DashboardAnalysisService,
)


ALLOWED_EXTENSIONS = {
    ".csv",
    ".xlsx",
    ".parquet",
}

MAX_UPLOAD_BYTES = 25 * 1024 * 1024


def analyze_upload(filename: str, content: bytes, *, date_order="auto"):

    suffix = Path(filename).suffix.lower()

    if suffix not in ALLOWED_EXTENSIONS:

        raise ValueError(
            "Unsupported file format."
        )

    if not content:

        raise ValueError(
            "Uploaded file is empty."
        )

    if len(content) > MAX_UPLOAD_BYTES:

        raise ValueError(
            "File exceeds the 25 MB upload limit."
        )

    dataset_id = (
        "upload-" + sha256(content).hexdigest()
        + ("" if date_order == "auto" else "-" + date_order)
    )

    with TemporaryDirectory(
        prefix="costleak-upload-"
    ) as directory:

        path = Path(directory) / (
            "transactions" + suffix
        )

        path.write_bytes(content)

        return DashboardAnalysisService().analyze_file(
            path,
            dataset_id,
            date_order=date_order,
        )
