"""
Parser for Stripe charges CSV files.
"""
import uuid
import json
from typing import Dict
import duckdb
from .base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_charges(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Stripe charges CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_stripe_charges", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_stripe_charges (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields - using all column names from spec
            charge_id = get_field(row, 'charge_id', 'charge id', 'id', 'ID', default='')
            date_str = get_field(row, 'created', 'Created', 'date', 'Date', default='')
            amount_str = get_field(row, 'amount', 'Amount', default='0')
            amount_refunded_str = get_field(row, 'amount_refunded', 'Amount Refunded', default='0')
            amount_captured_str = get_field(row, 'amount_captured', 'Amount Captured', default='0')
            currency = get_field(row, 'currency', 'Currency', default='USD')
            description = get_field(row, 'description', 'Description', default='')
            balance_transaction = get_field(row, 'balance_transaction', 'Balance Transaction', default='')
            customer = get_field(row, 'customer', 'Customer', default='')
            payment_intent = get_field(row, 'payment_intent', 'Payment Intent', default='')
            payment_method = get_field(row, 'payment_method', 'Payment Method', default='')
            status = get_field(row, 'status', 'Status', default='')
            captured = get_field(row, 'captured', 'Captured', default='')
            paid = get_field(row, 'paid', 'Paid', default='')
            refunded = get_field(row, 'refunded', 'Refunded', default='')
            
            # Parse values
            event_datetime = parse_date(date_str)
            gross_amount = parse_amount(amount_str)
            refunded_amount = parse_amount(amount_refunded_str)
            net_amount = gross_amount - refunded_amount
            
            # Charges are inflows
            direction = 'inflow'
            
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
                'charge',
                charge_id,
                None,  # merchant_reference
                event_datetime,
                gross_amount,
                0.0,  # fees tracked separately
                net_amount,
                currency.upper(),
                direction,
                filename,
                raw_row_id,
                json.dumps({
                    'description': description,
                    'balance_transaction': balance_transaction,
                    'customer': customer,
                    'payment_intent': payment_intent,
                    'payment_method': payment_method,
                    'status': status,
                    'captured': captured,
                    'paid': paid,
                    'refunded': refunded,
                    'amount_captured': parse_amount(amount_captured_str),
                    'amount_refunded': refunded_amount
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing charge row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} charge events from {raw_count} raw rows"
    }

