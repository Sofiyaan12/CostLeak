"""Interactive upload flow. Each request reads its own file, without preview sessions."""
import csv
import io
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import polars as pl
from fastapi import UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse

from costleak.ingestion.adaptive import profile, hints
from costleak.ingestion.schema_intelligence import recognize
from costleak.ingestion.value_intelligence import profile_values, assess_compatibility
from costleak.ingestion.insights import summarize
from costleak.core.schema import REQUIRED_COLUMNS
from costleak.dashboard.services.analysis import DashboardAnalysisService
from costleak.dashboard.services import uploads
from costleak.ingestion.csv_headers import LOOKUP, _key, normalize_csv_headers
from costleak.ingestion.loader import DataLoader
from costleak.ingestion.dates import PaymentDateError
from costleak.ingestion.money import MoneyFormatError
from costleak.ingestion.diagnostics import MissingDataError, check_required_data
from costleak.ingestion.validator import DataValidator


def reject(message):
    raise HTTPException(422, detail=message)


def read_frame(path, preview):
    if path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as source:
            headers = next(csv.reader(source, strict=True))
        frame = pl.read_csv(path, infer_schema=False, n_rows=1000 if preview else None)
    elif path.suffix == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            row = next(r for r in book.worksheets[0].iter_rows(values_only=True)
                       if any(x is not None for x in r))
            headers = [str(x) if x is not None else "" for x in row]
            while headers and not headers[-1]:
                headers.pop()
        finally:
            book.close()
        check_headers(headers)
        frame = pl.read_excel(path, engine="calamine",
                              schema_overrides={h: pl.String for h in headers})
    else:
        frame = pl.read_parquet(path, n_rows=1000 if preview else None)
        headers = frame.columns
    check_headers(headers)
    if headers != frame.columns:
        reject("Headers changed while reading. Use unique text headings in the first row.")
    if not frame.height:
        reject("No transaction rows found.")
    return frame


def enriched_recognition(frame):
    matches = recognize(frame.columns)
    for match in matches:
        values = profile_values(frame[match["column"]].head(1000))
        match["value_profile"] = values
        for candidate in match["candidates"]:
            candidate["compatibility"] = assess_compatibility(candidate["field"], values)
    return matches


def check_headers(headers):
    if not headers or any(not h.strip() for h in headers) or len(set(headers)) != len(headers):
        reject("Every column needs a unique, non-empty heading.")


def suggestions(headers):
    candidates = {}
    for h in headers:
        key = LOOKUP.get(_key(h))
        if key:
            candidates.setdefault(key, []).append(h)
    return {k: v[0] for k,v in candidates.items() if len(v)==1}


def mapped(frame, mapping, order):
    if (not isinstance(mapping, dict) or set(mapping) != set(REQUIRED_COLUMNS)
            or any(not isinstance(v, str) or v not in frame.columns for v in mapping.values())
            or len(set(mapping.values())) != len(mapping)):
        reject("Select one distinct source column for each required field.")
    # Select by Series to avoid interpreting uploaded headers as expressions.
    df = pl.DataFrame([frame[mapping[k]].alias(k) for k in REQUIRED_COLUMNS])
    check_required_data(df)
    if df.schema["quantity"] == pl.String:
        bad = df["quantity"].str.strip_chars().cast(pl.Int64,strict=False).is_null()
        if bad.any():
            reject(f"Quantity must be a whole number. Check data row {bad.arg_true()[0]+1}.")
    else:
        quantities = df["quantity"]
        if quantities.dtype == pl.Boolean or (quantities != quantities.cast(pl.Int64)).any():
            reject("Quantity must contain whole numbers.")
    bad_code = ~df["currency"].cast(pl.String).str.strip_chars().str.contains(r"^[a-zA-Z]{3}$")
    if bad_code.any():
        reject(f"Use a three-letter currency code. Check data row {bad_code.arg_true()[0]+1}.")
    if df.schema["payment_date"] == pl.String:
        from costleak.ingestion.dates import parse_dates
        dates = df["payment_date"].str.strip_chars()
        try:
            parse_dates(dates.unique().to_list(), order)
        except PaymentDateError as exc:
            for i, text in enumerate(dates, 1):
                try:
                    parse_dates([text], order)
                except PaymentDateError as row_error:
                    reject(f"Payment date, data row {i}. {row_error}")
            reject(str(exc))
    df = DataLoader.apply_schema(df, date_order=order)
    validation = DataValidator().validate(df)
    if not validation.is_valid:
        reject(" ".join(f"{i.description} ({i.affected_rows} rows)." for i in validation.issues))
    return df


def install(router, lock, sessions, overview):
    @router.post("/import/{action}")
    def import_file(action: Literal["preview","validate","analyze","profile"],
                    file: UploadFile = File(...), mapping: str = Form("{}"),
                    value_field: str = Form(""), vendor_field: str = Form(""),
                    currency_field: str = Form(""), unit: str = Form(""),
                    reference: str = Form(""), date_field: str = Form(""),
                    date_order: Literal["auto","DMY","MDY"] = "auto", persist: bool = Form(False)):
        acquired = False
        try:
            filename = Path(file.filename or "").name
            suffix = Path(filename).suffix.lower()
            if suffix not in uploads.ALLOWED_EXTENSIONS:
                raise HTTPException(415, detail="Choose CSV, XLSX or Parquet.")
            acquired = lock.acquire(blocking=False)
            if not acquired:
                raise HTTPException(409, detail="Another import is running. Try again shortly.")
            limit = uploads.MAX_UPLOAD_BYTES
            if suffix==".csv" and action in ("preview","profile"):
                limit=64*1024*1024
            content = file.file.read(limit+1)
            if not content:
                reject("The file is empty.")
            if len(content) > limit:
                raise HTTPException(413, detail=f"Maximum size for this operation is {limit//1048576} MiB.")
            with TemporaryDirectory(prefix="costleak-preview-") as folder:
                path = Path(folder)/("transactions"+suffix)
                path.write_bytes(content)
                try:
                    frame = read_frame(path, action=="preview")
                    if action == "profile":
                        if any(x and x not in frame.columns for x in (reference,date_field)) or (reference and reference==date_field):
                            reject("Choose distinct source columns for reference and date.")
                        report=profile(frame.columns,frame.iter_rows(),reference or None,date_field or None)
                        try:
                            report["insights"]=summarize(frame,dict(reference=reference,date=date_field,
                                amount=value_field,vendor=vendor_field,currency=currency_field),
                                unit,date_order,json.loads(mapping),REQUIRED_COLUMNS,len(content)>uploads.MAX_UPLOAD_BYTES)
                        except ValueError:
                            reject("Check your mapping. Use each source column only once in the review.")
                        from costleak.ingestion.canonical import normalize
                        canonical_mapping = {k:v for k,v in json.loads(mapping).items() if v}
                        for k,v in (("total_amount",value_field),("payment_date",date_field),("currency",currency_field)):
                            if v and v not in [source for field,source in canonical_mapping.items() if field != k]:
                                canonical_mapping[k] = v
                        if vendor_field and vendor_field not in canonical_mapping.values() and not canonical_mapping.get("supplier_name"):
                            canonical_mapping["supplier_name"] = vendor_field
                        canonical_frame, report["canonical"] = normalize(frame,canonical_mapping,date_order,unit)
                        if persist:
                            from costleak.ingestion.warehouse import save
                            report["warehouse_id"] = save(canonical_frame, {"name":filename,"headers":frame.columns,"mapped":canonical_mapping,"rows":frame.height,"source_sha256":sha256(content).hexdigest(),"date_order":date_order,"unit":unit})
                        return JSONResponse(report,headers={"Cache-Control":"no-store"})
                    suggested = suggestions(frame.columns)
                    if action=="preview":
                        return JSONResponse({
                            "columns": frame.columns, "required": list(REQUIRED_COLUMNS),
                            "suggested": suggested, "hints":hints(frame.columns,suggested),
                            "schema_intelligence": enriched_recognition(frame),
                            "rows": [[None if x is None else str(x)[:120] for x in row]
                                     for row in frame.head(5).iter_rows()],
                        }, headers={"Cache-Control":"no-store"})
                    selection = json.loads(mapping)
                    df = mapped(frame, selection, date_order)
                except HTTPException:
                    raise
                except MissingDataError as exc:
                    return JSONResponse(status_code=422, content={
                        "detail":str(exc), "diagnostics":exc.diagnostics})
                except (PaymentDateError, MoneyFormatError) as exc:
                    reject(str(exc).replace("date_order=DMY or MDY","Day first or Month first"))
                except Exception:
                    reject("Check the file format, column headings, mapping and numeric values.")
                if action=="validate":
                    return {"count":df.height,"currencies":sorted(df["currency"].unique().to_list())}
                automatic = selection == suggested and len(frame.columns)==len(selection)
                if automatic and suffix==".csv":
                    content = normalize_csv_headers(content)
                dataset_id = "upload-" + sha256(content).hexdigest()
                if date_order != "auto":
                    dataset_id += "-" + date_order
                if not automatic:
                    dataset_id += "-map-" + sha256(json.dumps(selection,sort_keys=True).encode()).hexdigest()
                result = DashboardAnalysisService().analyze_frame(df,dataset_id)
                sid = sessions.add(result=result,dataset_name=filename,is_demo=False)
                return overview(sid,sessions.get(sid))
        finally:
            if acquired:
                lock.release()
            file.file.close()
