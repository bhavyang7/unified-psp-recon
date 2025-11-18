"""
Parser for Stripe disputes CSV files.
"""
import uuid
import json
from typing import Dict
import duckdb
from .base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_disputes(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Stripe disputes CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_stripe_disputes", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_stripe_disputes (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            dispute_id = get_field(row, 'dispute_id', 'dispute id', 'id', 'ID', default='')
            charge_id = get_field(row, 'charge_id', 'charge id', default='')
            date_str = get_field(row, 'created', 'Created', 'date', 'Date', default='')
            amount_str = get_field(row, 'amount', 'Amount', default='0')
            currency = get_field(row, 'currency', 'Currency', default='USD')
            status = get_field(row, 'status', 'Status', default='')
            reason = get_field(row, 'reason', 'Reason', default='')
            
            # Parse values
            event_datetime = parse_date(date_str)
            amount = parse_amount(amount_str)
            
            # Disputes are outflows (money lost)
            direction = 'outflow'
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO stripe_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, gross_amount, fee_amount, net_amount, currency,
                    direction, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'stripe',
                'dispute',
                dispute_id,
                charge_id,  # merchant_reference = charge_id for disputes
                event_datetime,
                amount,
                0.0,  # fees tracked separately
                amount,
                currency.upper(),
                direction,
                filename,
                raw_row_id,
                json.dumps({'charge_id': charge_id, 'status': status, 'reason': reason})
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing dispute row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} dispute events from {raw_count} raw rows"
    }

