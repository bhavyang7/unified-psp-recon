"""
Parser for Adyen Aggregated Settlement Detail Report.
"""
import uuid
import json
from typing import Dict
import duckdb
from ..stripe.base import parse_csv_to_dict, insert_raw_data, parse_date, parse_amount, get_field


def parse_aggregated_settlement(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """Parse Adyen Aggregated Settlement CSV."""
    rows = parse_csv_to_dict(contents)
    
    # Insert into raw table
    raw_count = insert_raw_data(conn, "raw_adyen_aggregated_settlement", rows)
    
    # Normalize to events
    event_count = 0
    for row in rows:
        try:
            event_id = str(uuid.uuid4())
            raw_row_id = str(uuid.uuid4())
            
            # Insert raw row with ID
            conn.execute(
                "INSERT OR REPLACE INTO raw_adyen_aggregated_settlement (id, raw_data) VALUES (?, ?)",
                [raw_row_id, json.dumps(row)]
            )
            
            # Extract fields
            batch_number = get_field(row, 'Batch Number', 'batch number', 'Batch', default='')
            batch_closed_date = get_field(row, 'Batch Closed Date', 'batch closed date', 'Date', default='')
            creation_date = get_field(row, 'Creation Date', 'creation date', default='')
            journal_type = get_field(row, 'Journal Type', 'journal type', default='')
            
            # Amounts - Gross
            gross_debit = parse_amount(get_field(row, 'Gross Debit (GC)', 'gross debit', 'Gross Debit', default='0'))
            gross_credit = parse_amount(get_field(row, 'Gross Credit (GC)', 'gross credit', 'Gross Credit', default='0'))
            gross_amount = gross_credit - gross_debit
            
            # Amounts - Net
            net_debit = parse_amount(get_field(row, 'Net Debit (NC)', 'net debit', 'Net Debit', default='0'))
            net_credit = parse_amount(get_field(row, 'Net Credit (NC)', 'net credit', 'Net Credit', default='0'))
            net_amount = net_credit - net_debit
            
            # Fees
            bank_card_commission = parse_amount(get_field(row, 'Bank/Card Commission (NC)', 'bank/card commission', 'Commission', default='0'))
            dcc_markup = parse_amount(get_field(row, 'DCC Markup (NC)', 'dcc markup', 'Markup', default='0'))
            fee_amount = bank_card_commission + dcc_markup
            
            currency = get_field(row, 'Net Currency', 'net currency', 'Currency', default='USD')
            payment_method = get_field(row, 'Payment Method', 'payment method', default='')
            num_txs = get_field(row, 'Num Txs', 'num txs', 'Number of Transactions', default='0')
            
            # Parse date
            event_datetime = parse_date(batch_closed_date if batch_closed_date else creation_date)
            
            # Determine direction
            direction = 'inflow' if net_amount >= 0 else 'outflow'
            
            # Insert normalized event
            conn.execute("""
                INSERT OR REPLACE INTO adyen_events (
                    id, provider, provider_event_type, psp_reference, merchant_reference,
                    event_datetime, gross_amount, fee_amount, net_amount, currency,
                    payment_method, direction, batch_id, report_source, raw_row_id, extra
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                event_id,
                'adyen',
                f'aggregated_{journal_type.lower()}',
                batch_number,  # Use batch as reference
                None,  # merchant_reference
                event_datetime,
                gross_amount,
                fee_amount,
                net_amount,
                currency.upper(),
                payment_method,
                direction,
                batch_number,
                filename,
                raw_row_id,
                json.dumps({
                    'company_account': get_field(row, 'Company Account', default=''),
                    'merchant_account': get_field(row, 'Merchant Account', default=''),
                    'country_code': get_field(row, 'Country Code', default=''),
                    'store': get_field(row, 'Store', default=''),
                    'terminal_id': get_field(row, 'Terminal ID', default=''),
                    'num_txs': num_txs
                })
            ])
            event_count += 1
        except Exception as e:
            print(f"Error parsing aggregated settlement row: {e}")
            continue
    
    conn.commit()
    return {
        "count": event_count,
        "raw_count": raw_count,
        "message": f"Imported {event_count} aggregated settlement events from {raw_count} raw rows"
    }

