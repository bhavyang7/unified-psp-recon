"""
Parser for Adyen Disputes Report.
"""
import uuid
import json
from typing import Dict
import duckdb
from ..stripe.base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_disputes(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Adyen Disputes CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_adyen_disputes", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_adyen_disputes (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            psp_reference = get_field(row, 'PSP Reference', 'psp reference', 'Psp Reference', default='')
            merchant_reference = get_field(row, 'Merchant Reference', 'merchant reference', default='')
            chargeback_date = get_field(row, 'Chargeback Date', 'chargeback date', 'Date', default='')
            stage = get_field(row, 'Stage', 'stage', default='')
            
            # Amounts
            chargeback_amount = parse_amount(get_field(row, 'Chargeback Amount', 'chargeback amount', 'Amount', default='0'))
            
            # Fees
            scheme_fees = parse_amount(get_field(row, 'Scheme Fees', 'scheme fees', default='0'))
            interchange = parse_amount(get_field(row, 'Interchange', 'interchange', default='0'))
            commission = parse_amount(get_field(row, 'Commission', 'commission', default='0'))
            fee_amount = scheme_fees + interchange + commission
            
            currency = get_field(row, 'Chargeback Currency', 'chargeback currency', 'Currency', default='USD')
            batch_number = get_field(row, 'Batch Number', 'batch number', default='')
            reason_code = get_field(row, 'Reason Code', 'reason code', default='')
            
            # Parse date
            event_datetime = parse_date(chargeback_date)
            
            # Disputes are outflows (money lost)
            direction = 'outflow'
            net_amount = -(chargeback_amount + fee_amount)  # Negative for outflows
            gross_amount = chargeback_amount
            
            # Determine event type from stage
            event_type = stage.lower() if stage else 'dispute'
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO adyen_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, gross_amount, fee_amount, net_amount, currency,
                    direction, batch_id, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'adyen',
                event_type,
                psp_reference,
                merchant_reference,
                event_datetime,
                gross_amount,
                fee_amount,
                net_amount,
                currency.upper(),
                direction,
                batch_number,
                filename,
                raw_row_id,
                json.dumps({
                    'company_account': get_field(row, 'Company Account', default=''),
                    'merchant_account': get_field(row, 'Merchant Account', default=''),
                    'reason_code': reason_code,
                    'arn': get_field(row, 'Arn', 'arn', default=''),
                    'retrieval_reference': get_field(row, 'Retrieval Reference', default='')
                })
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

