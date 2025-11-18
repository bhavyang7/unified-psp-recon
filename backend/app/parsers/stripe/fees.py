"""
Parser for Stripe fees CSV files.
"""
import uuid
import json
from typing import Dict
import duckdb
from .base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_fees(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Stripe fees CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_stripe_fees", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_stripe_fees (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            fee_id = get_field(row, 'fee_id', 'fee id', 'id', 'ID', default='')
            date_str = get_field(row, 'created', 'Created', 'date', 'Date', default='')
            amount_str = get_field(row, 'amount', 'Amount', default='0')
            currency = get_field(row, 'currency', 'Currency', default='USD')
            fee_type = get_field(row, 'fee_type', 'Fee Type', 'type', 'Type', default='')
            transaction_id = get_field(row, 'transaction_id', 'transaction id', 'balance_transaction_id', default='')
            
            # Parse values
            event_datetime = parse_date(date_str)
            amount = parse_amount(amount_str)
            
            # Fees are outflows (money deducted)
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
                'fee',
                fee_id,
                transaction_id,  # merchant_reference = transaction_id for fees
                event_datetime,
                0.0,  # gross = 0 for fees
                amount,  # fee_amount
                -amount,  # net is negative (outflow)
                currency.upper(),
                direction,
                filename,
                raw_row_id,
                json.dumps({'fee_type': fee_type, 'transaction_id': transaction_id})
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing fee row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} fee events from {raw_count} raw rows"
    }

