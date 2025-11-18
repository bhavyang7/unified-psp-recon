"""
Parser for Adyen Payment Accounting Report.
"""
import uuid
import json
from typing import Dict
import duckdb
from ..stripe.base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_payment_accounting(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Adyen Payment Accounting CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_adyen_payment_accounting", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_adyen_payment_accounting (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            psp_reference = get_field(row, 'Psp Reference', 'psp reference', 'PSP Reference', default='')
            merchant_reference = get_field(row, 'Merchant Reference', 'merchant reference', default='')
            record_type = get_field(row, 'Record Type', 'record type', default='')
            booking_date = get_field(row, 'Booking Date', 'booking date', 'Date', default='')
            
            # Amounts - Settlement Currency
            payable = parse_amount(get_field(row, 'Payable (SC)', 'payable', default='0'))
            commission = parse_amount(get_field(row, 'Commission (SC)', 'commission', default='0'))
            markup = parse_amount(get_field(row, 'Markup (SC)', 'markup', default='0'))
            scheme_fees = parse_amount(get_field(row, 'Scheme Fees (SC)', 'scheme fees', default='0'))
            interchange = parse_amount(get_field(row, 'Interchange (SC)', 'interchange', default='0'))
            fee_amount = commission + markup + scheme_fees + interchange
            
            # Payment Currency amounts
            received = parse_amount(get_field(row, 'Received (PC)', 'received', default='0'))
            authorised = parse_amount(get_field(row, 'Authorised (PC)', 'authorised', default='0'))
            captured = parse_amount(get_field(row, 'Captured (PC)', 'captured', default='0'))
            
            # Use payable as net, or calculate from captured
            net_amount = payable if payable != 0 else (captured - fee_amount)
            gross_amount = captured if captured != 0 else (net_amount + fee_amount)
            
            currency = get_field(row, 'Settlement Currency', 'settlement currency', 'Currency', default='USD')
            payment_method = get_field(row, 'Payment Method', 'payment method', default='')
            payment_method_variant = get_field(row, 'Payment Method Variant', 'payment method variant', default='')
            
            # Parse dates
            event_datetime = parse_date(booking_date)
            booking_datetime = event_datetime  # Same for payment accounting
            
            # Determine direction
            direction = 'inflow' if net_amount >= 0 else 'outflow'
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO adyen_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, booking_datetime, gross_amount, fee_amount, net_amount, currency,
                    payment_method, payment_method_variant, direction, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'adyen',
                record_type.lower(),
                psp_reference,
                merchant_reference,
                event_datetime,
                booking_datetime,
                gross_amount,
                fee_amount,
                net_amount,
                currency.upper(),
                payment_method,
                payment_method_variant,
                direction,
                filename,
                raw_row_id,
                json.dumps({
                    'company_account': get_field(row, 'Company Account', default=''),
                    'merchant_account': get_field(row, 'Merchant Account', default=''),
                    'main_currency': get_field(row, 'Main Currency', default=''),
                    'main_amount': get_field(row, 'Main Amount', default=''),
                    'received': received,
                    'authorised': authorised,
                    'captured': captured
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing payment accounting row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} payment accounting events from {raw_count} raw rows"
    }

