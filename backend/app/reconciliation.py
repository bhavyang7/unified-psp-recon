"""
Reconciliation logic for matching transactions across PSPs.
"""
import duckdb
from typing import List, Dict, Any
from datetime import datetime


def reconcile_transactions(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """
    Perform reconciliation and return summary statistics.
    """
    # Get total transactions per PSP
    totals = conn.execute("""
        SELECT 
            psp,
            COUNT(*) as count,
            SUM(amount) as total_amount,
            currency
        FROM transactions
        GROUP BY psp, currency
    """).fetchall()
    
    # Get mismatches
    mismatches = conn.execute("""
        SELECT * FROM reconciliation_mismatches
        ORDER BY date DESC
        LIMIT 100
    """).fetchall()
    
    # Get unmatched transactions
    unmatched = conn.execute("""
        SELECT 
            psp,
            COUNT(*) as count,
            SUM(amount) as total_amount
        FROM transactions t1
        WHERE NOT EXISTS (
            SELECT 1 FROM transactions t2
            WHERE t2.reference = t1.reference
            AND t2.psp != t1.psp
            AND t2.date = t1.date
        )
        GROUP BY psp
    """).fetchall()
    
    return {
        "totals": [{"psp": r[0], "count": r[1], "total": float(r[2]), "currency": r[3]} for r in totals],
        "mismatches": [dict(zip(["psp1", "psp2", "date", "amount1", "amount2", "difference", "reference", "description"], r)) for r in mismatches],
        "unmatched": [{"psp": r[0], "count": r[1], "total": float(r[2])} for r in unmatched]
    }


def export_all_tables(conn: duckdb.DuckDBPyConnection) -> Dict[str, List[Dict]]:
    """Export all tables as dictionaries for JSON export."""
    tables = ["transactions", "fees", "payouts"]
    result = {}
    
    for table in tables:
        query_result = conn.execute(f"SELECT * FROM {table}")
        columns = [desc[0] for desc in query_result.description]
        rows = query_result.fetchall()
        result[table] = [dict(zip(columns, row)) for row in rows]
    
    return result

