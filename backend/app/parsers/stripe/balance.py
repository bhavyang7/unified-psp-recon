"""
Parser for Stripe balance_transactions CSV files.
"""
import uuid
import json
from typing import Dict, List
import duckdb
from .base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_balance_transactions(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Stripe balance transactions CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_stripe_balance_transactions", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_stripe_balance_transactions (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields - using all possible column names from spec
            event_type = get_field(row, 'type', 'Type', 'reporting_category', 'Reporting Category', default='unknown')
            date_str = get_field(row, 'created', 'Created', 'date', 'Date', 'available_on', 'Available On', default='')
            amount_str = get_field(row, 'amount', 'Amount', default='0')
            fee_str = get_field(row, 'fee', 'Fee', default='0')
            net_str = get_field(row, 'net', 'Net', default='0')
            currency = get_field(row, 'currency', 'Currency', default='USD')
            description = get_field(row, 'description', 'Description', default='')
            reference = get_field(row, 'id', 'ID', 'balance_transaction_id', default='')
            source = get_field(row, 'source', 'Source', default='')
            status = get_field(row, 'status', 'Status', default='')
            exchange_rate = get_field(row, 'exchange_rate', 'Exchange Rate', default='')
            
            # Parse values
            event_datetime = parse_date(date_str)
            gross_amount = parse_amount(amount_str)
            fee_amount = parse_amount(fee_str)
            net_amount = parse_amount(net_str) if net_str else (gross_amount - fee_amount)
            
            # Determine direction
            direction = 'inflow' if gross_amount >= 0 else 'outflow'
            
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
                event_type.lower(),
                reference,
                None,  # merchant_reference
                event_datetime,
                gross_amount,
                fee_amount,
                net_amount,
                currency.upper(),
                direction,
                filename,
                raw_row_id,
                json.dumps({
                    'description': description,
                    'source': source,
                    'status': status,
                    'exchange_rate': exchange_rate,
                    'fee_details': get_field(row, 'fee_details', 'Fee Details', default=''),
                    'reporting_category': get_field(row, 'reporting_category', 'Reporting Category', default='')
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing balance transaction row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} balance transactions from {raw_count} raw rows"
    }

