"""
Base parser for Stripe CSV files.
"""
import csv
import io
import json
import uuid
from datetime import datetime
from typing import Dict, List, Any
import duckdb


def parse_csv_to_dict(contents: bytes) -> List[Dict[str, str]]:
    """Parse CSV bytes to list of dictionaries."""
    text = contents.decode('utf-8')
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


def insert_raw_data(conn: duckdb.DuckDBPyConnection, table_name: str, rows: List[Dict[str, str]]) -> int:
    """Insert raw CSV rows into raw table."""
    count = 0
    for row in rows:
        row_id = str(uuid.uuid4())
        conn.execute(
            f"INSERT OR REPLACE INTO {table_name} (id, raw_data) VALUES (?, ?)",
            [row_id, json.dumps(row)]
        )
        count += 1
    conn.commit()
    return count


def parse_date(date_str: str, formats: List[str] = None) -> datetime:
    """Parse date string with multiple format attempts."""
    if formats is None:
        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d',
            '%m/%d/%Y',
            '%m/%d/%Y %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%dT%H:%M:%S%z'
        ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except (ValueError, AttributeError):
            continue
    
    # Fallback to current time
    return datetime.now()


def parse_amount(amount_str: str) -> float:
    """Parse amount string, handling currency symbols and commas."""
    if not amount_str:
        return 0.0
    
    # Remove currency symbols, commas, whitespace
    cleaned = str(amount_str).replace(',', '').replace('$', '').replace('€', '').replace('£', '').strip()
    
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def get_field(row: Dict[str, str], *field_names: str, default: Any = None) -> Any:
    """Get field value from row, trying multiple possible field names."""
    for field_name in field_names:
        # Try exact match
        if field_name in row:
            return row[field_name]
        # Try case-insensitive
        for key in row.keys():
            if key.lower() == field_name.lower():
                return row[key]
    return default

