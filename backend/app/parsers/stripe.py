"""
Stripe CSV parser for balance_change_from_activity and payouts files.
"""
import csv
import io
import duckdb
from datetime import datetime
from typing import Dict, Any
import uuid
import json


def parse_stripe_file(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict[str, Any]:
    """Parse Stripe CSV file and insert into database."""
    text = contents.decode('utf-8')
    reader = csv.DictReader(io.StringIO(text))
    
    count = 0
    
    for row in reader:
        # Determine file type and parse accordingly
        filename_lower = filename.lower()
        if "payout" in filename_lower and "balance_change" not in filename_lower and "activity" not in filename_lower:
            count += _parse_payout_row(conn, row)
        else:
            # Default to activity row parsing for balance_change, activity, ending_balance, reconciliation, itemized files
            count += _parse_activity_row(conn, row)
    
    conn.commit()
    
    return {
        "count": count,
        "message": f"Imported {count} records from Stripe file"
    }


def _parse_activity_row(conn: duckdb.DuckDBPyConnection, row: Dict[str, str]) -> int:
    """Parse a single activity row."""
    try:
        # Common Stripe activity fields
        date_str = row.get('Date', row.get('date', ''))
        amount_str = row.get('Amount', row.get('amount', '0'))
        currency = row.get('Currency', row.get('currency', 'USD'))
        description = row.get('Description', row.get('description', ''))
        reference = row.get('id', row.get('ID', row.get('charge_id', '')))
        type_field = row.get('Type', row.get('type', 'unknown'))
        
        # Parse date
        try:
            date = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S').date()
        except:
            try:
                date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except:
                date = datetime.now().date()
        
        # Parse amount (remove currency symbols, handle negatives)
        amount = float(amount_str.replace(',', '').replace('$', '').replace('€', '').strip())
        
        # Generate ID if missing
        if not reference:
            reference = str(uuid.uuid4())
        
        transaction_id = f"stripe_{reference}_{date}"
        
        # Insert transaction
        conn.execute("""
            INSERT OR REPLACE INTO transactions 
            (id, psp, date, amount, currency, description, reference, type, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            transaction_id,
            'stripe',
            date,
            amount,
            currency,
            description,
            reference,
            type_field.lower(),
            json.dumps(row)
        ])
        
        # If it's a fee, also insert into fees table
        if 'fee' in type_field.lower():
            fee_id = f"stripe_fee_{reference}_{date}"
            conn.execute("""
                INSERT OR REPLACE INTO fees
                (id, psp, transaction_id, date, amount, currency, fee_type, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                fee_id,
                'stripe',
                transaction_id,
                date,
                abs(amount) if amount < 0 else amount,
                currency,
                type_field,
                json.dumps(row)
            ])
        
        return 1
    except Exception as e:
        print(f"Error parsing row: {e}")
        return 0


def _parse_payout_row(conn: duckdb.DuckDBPyConnection, row: Dict[str, str]) -> int:
    """Parse a single payout row."""
    try:
        date_str = row.get('Arrival Date', row.get('arrival_date', row.get('Date', '')))
        amount_str = row.get('Amount', row.get('amount', '0'))
        currency = row.get('Currency', row.get('currency', 'USD'))
        payout_id = row.get('id', row.get('ID', str(uuid.uuid4())))
        status = row.get('Status', row.get('status', 'unknown'))
        
        try:
            date = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S').date()
        except:
            try:
                date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except:
                date = datetime.now().date()
        
        amount = float(amount_str.replace(',', '').replace('$', '').replace('€', '').strip())
        
        conn.execute("""
            INSERT OR REPLACE INTO payouts
            (id, psp, date, amount, currency, status, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [
            f"stripe_payout_{payout_id}",
            'stripe',
            date,
            amount,
            currency,
            status,
            json.dumps(row)
        ])
        
        return 1
    except Exception as e:
        print(f"Error parsing payout row: {e}")
        return 0

