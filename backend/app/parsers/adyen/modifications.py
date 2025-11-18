"""
Parser for Adyen Modifications Report.
"""
import uuid
import json
from typing import Dict
import duckdb
from ..stripe.base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_modifications(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Adyen Modifications CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_adyen_modifications", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_adyen_modifications (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            psp_reference = get_field(row, 'PSP Reference', 'psp reference', 'Psp Reference', default='')
            merchant_reference = get_field(row, 'Merchant Reference', 'merchant reference', default='')
            modification_reference = get_field(row, 'Modification Reference', 'modification reference', default='')
            modification_type = get_field(row, 'Modification Type', 'modification type', 'Type', default='')
            creation_date = get_field(row, 'Creation Date', 'creation date', 'Date', default='')
            
            # Amounts
            gross_amount = parse_amount(get_field(row, 'Gross Amount', 'gross amount', default='0'))
            net_amount = parse_amount(get_field(row, 'Net Amount', 'net amount', default='0'))
            
            # Fees
            commission = parse_amount(get_field(row, 'Commission', 'commission', default='0'))
            markup = parse_amount(get_field(row, 'Markup', 'markup', default='0'))
            scheme_fees = parse_amount(get_field(row, 'Scheme Fees', 'scheme fees', default='0'))
            interchange = parse_amount(get_field(row, 'Interchange', 'interchange', default='0'))
            fee_amount = commission + markup + scheme_fees + interchange
            
            currency = get_field(row, 'Net Currency', 'net currency', 'Currency', default='USD')
            payment_method_variant = get_field(row, 'Payment Method Variant', 'payment method variant', default='')
            batch_number = get_field(row, 'Batch Number', 'batch number', default='')
            
            # Parse date
            event_datetime = parse_date(creation_date)
            
            # Determine direction based on modification type
            if modification_type.lower() in ['refund', 'cancel']:
                direction = 'outflow'
            else:  # capture
                direction = 'inflow'
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO adyen_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, gross_amount, fee_amount, net_amount, currency,
                    payment_method_variant, direction, batch_id, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'adyen',
                modification_type.lower(),
                psp_reference,
                merchant_reference,
                event_datetime,
                gross_amount,
                fee_amount,
                net_amount,
                currency.upper(),
                payment_method_variant,
                direction,
                batch_number,
                filename,
                raw_row_id,
                json.dumps({
                    'company_account': get_field(row, 'Company Account', default=''),
                    'merchant_account': get_field(row, 'Merchant Account', default=''),
                    'modification_reference': modification_reference
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing modification row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} modification events from {raw_count} raw rows"
    }

