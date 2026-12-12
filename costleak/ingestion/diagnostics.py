"""Report missing required fields without exposing transaction contents."""
from costleak.core.schema import REQUIRED_COLUMNS


class MissingDataError(ValueError):
    def __init__(self, rows, missing, fields):
        self.diagnostics = {
            "code": "missing_data",
            "data_rows": rows,
            "missing_columns": missing,
            "fields": fields,
        }
        messages = []
        if rows == 0:
            messages.append("No data rows found.")
        if missing:
            messages.append("Missing required columns: " + ", ".join(missing) + ".")
        for field in fields:
            sample = ", ".join(map(str, field["sample_rows"]))
            messages.append(f"Missing values in {field['column']} = {field['count']} "
                            f"(data rows {sample}).")
        if fields:
            messages.append("Rows start at 1 after the header. Up to five shown per field.")
        super().__init__(" ".join(messages))


def check_required_data(df):
    import polars as pl
    schema = df.schema
    missing = [key for key in REQUIRED_COLUMNS if key not in schema]
    checks = {}
    for key in REQUIRED_COLUMNS:
        if key not in schema:
            continue
        value = pl.col(key)
        mask = value.is_null()
        if schema[key] == pl.String:
            mask = mask | (value.str.strip_chars() == "")
        elif schema[key] in (pl.Float32, pl.Float64):
            mask = mask | value.is_nan()
        checks[key] = mask
    fields = []
    if checks and df.height:
        counts = df.select([mask.sum().alias(key) for key, mask in checks.items()]).row(0, named=True)
        for key, count in counts.items():
            if count:
                indices = df.select(checks[key].arg_true().head(5)).to_series().to_list()
                fields.append({"column": key, "count": count,
                               "sample_rows": [i + 1 for i in indices]})
    if missing or fields or not df.height:
        raise MissingDataError(df.height, missing, fields)
