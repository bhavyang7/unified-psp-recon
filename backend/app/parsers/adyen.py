"""
Adyen CSV parser for settlement detail reports.
"""
import csv
import io
import duckdb
from datetime import datetime
from typing import Dict, Any
import uuid
import json


def parse_adyen_file(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict[str, Any]:
    """Parse Adyen CSV file and insert into database."""
    text = contents.decode('utf-8')
    reader = csv.DictReader(io.StringIO(text))
    
    count = 0
    
    for row in reader:
        count += _parse_settlement_row(conn, row)
    
    conn.commit()
    
    return {
        "count": count,
        "message": f"Imported {count} records from Adyen file"
    }


def _parse_settlement_row(conn: duckdb.DuckDBPyConnection, row: Dict[str, str]) -> int:
    """Parse a single Adyen settlement row."""
    try:
        # Adyen settlement fields (may vary by report type)
        date_str = row.get('Settlement Date', row.get('settlement_date', row.get('Date', '')))
        amount_str = row.get('Amount', row.get('amount', row.get('Net Amount', '0')))
        currency = row.get('Currency', row.get('currency', 'USD'))
        description = row.get('Description', row.get('description', row.get('Type', '')))
        reference = row.get('Merchant Reference', row.get('merchant_reference', row.get('PSP Reference', '')))
        type_field = row.get('Type', row.get('type', 'settlement'))
        
        # Parse date
        try:
            date = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S').date()
        except:
            try:
                date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except:
                date = datetime.now().date()
        
        # Parse amount
        amount = float(str(amount_str).replace(',', '').replace('$', '').replace('€', '').strip())
        
        # Generate ID if missing
        if not reference:
            reference = str(uuid.uuid4())
        
        transaction_id = f"adyen_{reference}_{date}"
        
        # Insert transaction
        conn.execute("""
            INSERT OR REPLACE INTO transactions 
            (id, psp, date, amount, currency, description, reference, type, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            transaction_id,
            'adyen',
            date,
            amount,
            currency,
            description,
            reference,
            type_field.lower(),
            json.dumps(row)
        ])
        
        # Check for fee entries
        if 'fee' in type_field.lower() or 'commission' in type_field.lower():
            fee_id = f"adyen_fee_{reference}_{date}"
            conn.execute("""
                INSERT OR REPLACE INTO fees
                (id, psp, transaction_id, date, amount, currency, fee_type, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                fee_id,
                'adyen',
                transaction_id,
                date,
                abs(amount) if amount < 0 else amount,
                currency,
                type_field,
                json.dumps(row)
            ])
        
        # Check for payout entries
        if 'settlement' in type_field.lower() and amount > 0:
            payout_id = f"adyen_payout_{reference}_{date}"
            conn.execute("""
                INSERT OR REPLACE INTO payouts
                (id, psp, date, amount, currency, status, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, [
                payout_id,
                'adyen',
                date,
                amount,
                currency,
                'settled',
                json.dumps(row)
            ])
        
        return 1
    except Exception as e:
        print(f"Error parsing Adyen row: {e}")
        return 0

