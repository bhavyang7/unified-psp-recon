"""
DuckDB database setup and utilities for unified PSP reconciliation.
"""
import duckdb
from pathlib import Path
from typing import Optional

DB_PATH = Path("ledger.duckdb")


def get_db() -> duckdb.DuckDBPyConnection:
    """Get or create DuckDB connection."""
    conn = duckdb.connect(str(DB_PATH))
    return conn


def init_schema(conn: Optional[duckdb.DuckDBPyConnection] = None):
    """Initialize database schema with unified tables."""
    if conn is None:
        conn = get_db()
    
    # Unified transactions table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id VARCHAR PRIMARY KEY,
            psp VARCHAR NOT NULL,
            date DATE NOT NULL,
            amount DECIMAL(18, 2) NOT NULL,
            currency VARCHAR(3) NOT NULL,
            description TEXT,
            reference VARCHAR,
            type VARCHAR,  -- 'charge', 'refund', 'fee', 'payout', etc.
            metadata JSON
        )
    """)
    
    # Unified fees table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fees (
            id VARCHAR PRIMARY KEY,
            psp VARCHAR NOT NULL,
            transaction_id VARCHAR,
            date DATE NOT NULL,
            amount DECIMAL(18, 2) NOT NULL,
            currency VARCHAR(3) NOT NULL,
            fee_type VARCHAR,
            metadata JSON
        )
    """)
    
    # Unified payouts table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS payouts (
            id VARCHAR PRIMARY KEY,
            psp VARCHAR NOT NULL,
            date DATE NOT NULL,
            amount DECIMAL(18, 2) NOT NULL,
            currency VARCHAR(3) NOT NULL,
            status VARCHAR,
            metadata JSON
        )
    """)
    
    # Reconciliation mismatches view
    conn.execute("""
        CREATE OR REPLACE VIEW reconciliation_mismatches AS
        SELECT 
            t1.psp as psp1,
            t2.psp as psp2,
            t1.date,
            t1.amount as amount1,
            t2.amount as amount2,
            (t1.amount - COALESCE(t2.amount, 0)) as difference,
            t1.reference,
            t1.description
        FROM transactions t1
        LEFT JOIN transactions t2 
            ON t1.reference = t2.reference 
            AND t1.date = t2.date
            AND t1.psp != t2.psp
        WHERE t2.id IS NULL OR ABS(t1.amount - t2.amount) > 0.01
    """)
    
    conn.commit()
    return conn

