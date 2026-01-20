# app/validators.py

def validate_result(result: dict):
    if result.get("document_type") != "ATTENDANCE_SHEET":
        raise ValueError("Invalid document type")

    entries = result.get("entries")
    if not isinstance(entries, list):
        raise ValueError("Entries must be a list")

    for row in entries:
        if not isinstance(row, dict):
            raise ValueError("Invalid row format")
