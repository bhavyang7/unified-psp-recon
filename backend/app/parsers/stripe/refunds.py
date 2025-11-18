"""
Parser for Stripe refunds CSV files.
"""
import uuid
import json
from typing import Dict
import duckdb
from .base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_refunds(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Stripe refunds CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_stripe_refunds", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_stripe_refunds (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            refund_id = get_field(row, 'refund_id', 'refund id', 'id', 'ID', default='')
            charge_id = get_field(row, 'charge_id', 'charge id', default='')
            date_str = get_field(row, 'created', 'Created', 'date', 'Date', default='')
            amount_str = get_field(row, 'amount', 'Amount', default='0')
            currency = get_field(row, 'currency', 'Currency', default='USD')
            reason = get_field(row, 'reason', 'Reason', default='')
            
            # Parse values
            event_datetime = parse_date(date_str)
            amount = parse_amount(amount_str)
            
            # Refunds are outflows (money going back)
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
                'refund',
                refund_id,
                charge_id,  # merchant_reference = charge_id for refunds
                event_datetime,
                amount,
                0.0,  # fees tracked separately
                amount,
                currency.upper(),
                direction,
                filename,
                raw_row_id,
                json.dumps({'charge_id': charge_id, 'reason': reason})
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing refund row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} refund events from {raw_count} raw rows"
    }

