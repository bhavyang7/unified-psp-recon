"""
Parser for Stripe payouts CSV files.
"""
import uuid
import json
from typing import Dict
import duckdb
from .base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_payouts(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Stripe payouts CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_stripe_payouts", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_stripe_payouts (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields - using all column names from spec
            payout_id = get_field(row, 'id', 'ID', 'payout_id', default='')
            date_str = get_field(row, 'arrival_date', 'Arrival Date', 'date', 'Date', 'created', 'Created', default='')
            amount_str = get_field(row, 'amount', 'Amount', default='0')
            currency = get_field(row, 'currency', 'Currency', default='USD')
            status = get_field(row, 'status', 'Status', default='')
            balance_transaction = get_field(row, 'balance_transaction', 'Balance Transaction', default='')
            destination = get_field(row, 'destination', 'Destination', default='')
            method = get_field(row, 'method', 'Method', default='')
            type_field = get_field(row, 'type', 'Type', default='')
            automatic = get_field(row, 'automatic', 'Automatic', default='')
            
            # Parse values
            event_datetime = parse_date(date_str)
            net_amount = parse_amount(amount_str)
            
            # Payouts are always outflows (money leaving Stripe to bank)
            direction = 'outflow'
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO stripe_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, gross_amount, fee_amount, net_amount, currency,
                    direction, payout_id, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'stripe',
                'payout',
                payout_id,
                None,  # merchant_reference
                event_datetime,
                net_amount,  # gross = net for payouts (no fees at payout level)
                0.0,  # fee_amount
                net_amount,
                currency.upper(),
                direction,
                payout_id,
                filename,
                raw_row_id,
                json.dumps({
                    'status': status,
                    'balance_transaction': balance_transaction,
                    'destination': destination,
                    'method': method,
                    'type': type_field,
                    'automatic': automatic
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing payout row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} payout events from {raw_count} raw rows"
    }

