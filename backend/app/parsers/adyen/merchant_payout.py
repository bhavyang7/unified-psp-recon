"""
Parser for Adyen Merchant Payout Detail Report.
"""
import uuid
import json
from typing import Dict
import duckdb
from ..stripe.base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_merchant_payout(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Adyen Merchant Payout CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_adyen_merchant_payout", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_adyen_merchant_payout (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            payout_date = get_field(row, 'Payout Date', 'payout date', 'Date', default='')
            batch = get_field(row, 'Batch', 'batch', default='')
            payout_amount = parse_amount(get_field(row, 'Payout Amount', 'payout amount', 'Amount', default='0'))
            
            # Parse date
            event_datetime = parse_date(payout_date)
            
            # Payouts are inflows (money received)
            direction = 'inflow'
            net_amount = payout_amount
            gross_amount = payout_amount
            fee_amount = 0.0  # Fees tracked separately in cost fields
            
            # Try to get currency from unnamed currency column or default
            currency = 'USD'  # Default, should be in CSV
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO adyen_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, gross_amount, fee_amount, net_amount, currency,
                    direction, batch_id, payout_id, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'adyen',
                'payout',
                batch,  # Use batch as reference
                None,  # merchant_reference
                event_datetime,
                gross_amount,
                fee_amount,
                net_amount,
                currency.upper(),
                direction,
                batch,
                batch,  # payout_id = batch
                filename,
                raw_row_id,
                json.dumps({
                    'account_code': get_field(row, 'Account Code', default=''),
                    'begin_date': get_field(row, 'Begin Date', default=''),
                    'end_date': get_field(row, 'End Date', default=''),
                    'payment_cost': parse_amount(get_field(row, 'Payment Cost', default='0')),
                    'fee': parse_amount(get_field(row, 'Fee', default='0')),
                    'invoice_deduction': parse_amount(get_field(row, 'Invoice Deduction', default='0')),
                    'reserve': parse_amount(get_field(row, 'Reserve', default='0'))
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing merchant payout row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} merchant payout events from {raw_count} raw rows"
    }

