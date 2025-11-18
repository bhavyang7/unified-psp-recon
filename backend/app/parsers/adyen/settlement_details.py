"""
Parser for Adyen Settlement Details Report (Transaction-Level).
"""
import uuid
import json
from typing import Dict
import duckdb
from ..stripe.base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_settlement_details(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Adyen Settlement Details CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_adyen_settlement_details", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_adyen_settlement_details (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields - using exact column names from spec
            psp_reference = get_field(row, 'Psp Reference', 'psp reference', 'PSP Reference', default='')
            merchant_reference = get_field(row, 'Merchant Reference', 'merchant reference', default='')
            event_type = get_field(row, 'Type', 'type', default='')
            creation_date = get_field(row, 'Creation Date', 'creation date', 'Date', default='')
            
            # Amounts - Gross
            gross_debit = parse_amount(get_field(row, 'Gross Debit (GC)', 'gross debit', 'Gross Debit', default='0'))
            gross_credit = parse_amount(get_field(row, 'Gross Credit (GC)', 'gross credit', 'Gross Credit', default='0'))
            gross_amount = gross_credit - gross_debit  # Credit is positive, debit is negative
            
            # Amounts - Net
            net_debit = parse_amount(get_field(row, 'Net Debit (NC)', 'net debit', 'Net Debit', default='0'))
            net_credit = parse_amount(get_field(row, 'Net Credit (NC)', 'net credit', 'Net Credit', default='0'))
            net_amount = net_credit - net_debit
            
            # Fees
            commission = parse_amount(get_field(row, 'Commission (NC)', 'commission', default='0'))
            markup = parse_amount(get_field(row, 'Markup (NC)', 'markup', default='0'))
            scheme_fees = parse_amount(get_field(row, 'Scheme Fees (NC)', 'scheme fees', default='0'))
            interchange = parse_amount(get_field(row, 'Interchange (NC)', 'interchange', default='0'))
            fee_amount = commission + markup + scheme_fees + interchange
            
            currency = get_field(row, 'Net Currency', 'net currency', 'Currency', default='USD')
            payment_method = get_field(row, 'Payment Method', 'payment method', default='')
            payment_method_variant = get_field(row, 'Payment Method Variant', 'payment method variant', default='')
            batch_number = get_field(row, 'Batch Number', 'batch number', default='')
            
            # Parse date
            event_datetime = parse_date(creation_date)
            
            # Determine direction
            direction = 'inflow' if net_amount >= 0 else 'outflow'
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO adyen_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, gross_amount, fee_amount, net_amount, currency,
                    payment_method, payment_method_variant, direction, batch_id, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'adyen',
                event_type.lower(),
                psp_reference,
                merchant_reference,
                event_datetime,
                gross_amount,
                fee_amount,
                net_amount,
                currency.upper(),
                payment_method,
                payment_method_variant,
                direction,
                batch_number,
                filename,
                raw_row_id,
                json.dumps({
                    'company_account': get_field(row, 'Company Account', default=''),
                    'merchant_account': get_field(row, 'Merchant Account', default=''),
                    'modification_reference': get_field(row, 'Modification Reference', default=''),
                    'exchange_rate': get_field(row, 'Exchange Rate', default='')
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing settlement detail row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} settlement detail events from {raw_count} raw rows"
    }

