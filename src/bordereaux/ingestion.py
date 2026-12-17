"""Read CSV and Excel bordereaux files without changing the source workbook."""

import csv
import io
import os
from typing import Dict, List, Tuple, Any

MAX_FILE_BYTES = 15 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


def read_uploaded_file(filename: str, file_bytes: bytes, sheet_name: str = "") -> Tuple[List[str], List[Dict[str, Any]], str]:
    if not filename or len(filename) > 180:
        raise ValueError("A valid filename is required (maximum 180 characters).")
    extension = os.path.splitext(filename.lower())[1]
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type. Upload a .csv or .xlsx file.")
    if not file_bytes:
        raise ValueError("The uploaded file is empty.")
    if len(file_bytes) > MAX_FILE_BYTES:
        raise ValueError("File exceeds the 15 MB upload limit.")

    if extension == ".csv":
        return _read_csv(file_bytes)
    return _read_xlsx(file_bytes, sheet_name)


def _read_csv(file_bytes: bytes) -> Tuple[List[str], List[Dict[str, Any]], str]:
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("Could not decode the CSV. Save it as UTF-8 and try again.")

    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    header_index, headers = _find_header_row(rows)
    if not headers:
        raise ValueError("Could not identify a header row in the CSV.")
    records = _records_from_rows(headers, rows[header_index + 1:])
    return headers, records, "CSV"


def _read_xlsx(file_bytes: bytes, sheet_name: str) -> Tuple[List[str], List[Dict[str, Any]], str]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise ValueError("Excel support is not installed. Run: pip install openpyxl") from exc

    try:
        workbook = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("Could not open this Excel workbook. Check that it is a valid .xlsx file.") from exc

    if sheet_name:
        if sheet_name not in workbook.sheetnames:
            raise ValueError("Worksheet not found. Available sheets: " + ", ".join(workbook.sheetnames))
        worksheet = workbook[sheet_name]
    else:
        worksheet = workbook[workbook.sheetnames[0]]

    rows = [list(row) for row in worksheet.iter_rows(values_only=True)]
    header_index, headers = _find_header_row(rows)
    if not headers:
        raise ValueError("Could not identify a header row in the selected worksheet.")
    records = _records_from_rows(headers, rows[header_index + 1:])
    selected_sheet = worksheet.title
    workbook.close()
    return headers, records, selected_sheet


def _find_header_row(rows: List[List[Any]]) -> Tuple[int, List[str]]:
    """Choose the first of the top 15 rows with the most non-empty cells (min 2)."""
    best_index = -1
    best_headers = []
    best_score = 1
    for index, row in enumerate(rows[:15]):
        headers = [str(value).strip() if value is not None else "" for value in row]
        score = len([value for value in headers if value])
        if score > best_score:
            best_index, best_headers, best_score = index, headers, score
    # Remove trailing empty columns while preserving positions of internal blanks.
    while best_headers and not best_headers[-1]:
        best_headers.pop()
    return best_index, best_headers


def _records_from_rows(headers: List[str], rows: List[List[Any]]) -> List[Dict[str, Any]]:
    records = []
    for row_number, row in enumerate(rows, start=1):
        if not row or not any(value not in (None, "") for value in row):
            continue
        record = {}
        for index, header in enumerate(headers):
            if not header:
                continue
            value = row[index] if index < len(row) else None
            if hasattr(value, "isoformat"):
                value = value.isoformat()
            record[header] = value
        record["_source_row"] = row_number
        records.append(record)
    return records
