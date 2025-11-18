"""
DuckDB database setup and utilities for Multi-PSP reconciliation.
New schema with raw tables and normalized events.
"""
import duckdb
from pathlib import Path
from typing import Optional
import uuid

DB_PATH = Path("recon.duckdb")


def get_db() -> duckdb.DuckDBPyConnection:
    """Get or create DuckDB connection."""
    conn = duckdb.connect(str(DB_PATH))
    return conn


def init_schema(conn: Optional[duckdb.DuckDBPyConnection] = None):
    """Initialize database schema with raw tables and normalized events."""
    if conn is None:
        conn = get_db()
    
    # ============================================
    # RAW TABLES (1:1 with CSV structure)
    # ============================================
    
    # Stripe Raw Tables
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_stripe_balance_transactions (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            -- All CSV columns stored as JSON for flexibility
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_stripe_charges (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_stripe_payouts (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_stripe_refunds (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_stripe_disputes (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_stripe_fees (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    # Adyen Raw Tables
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_adyen_settlement_details (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_adyen_payment_accounting (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_adyen_modifications (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_adyen_disputes (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_adyen_merchant_payout (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_adyen_aggregated_settlement (
            id UUID PRIMARY KEY,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            raw_data JSON
        )
    """)
    
    # ============================================
    # NORMALIZED EVENT TABLES
    # ============================================
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS stripe_events (
            id UUID PRIMARY KEY,
            provider VARCHAR DEFAULT 'stripe',
            provider_event_type VARCHAR NOT NULL,
            psp_reference VARCHAR,
            merchant_reference VARCHAR,
            event_datetime TIMESTAMP NOT NULL,
            booking_datetime TIMESTAMP,
            batch_id VARCHAR,
            payout_id VARCHAR,
            gross_amount DOUBLE NOT NULL,
            fee_amount DOUBLE DEFAULT 0,
            net_amount DOUBLE NOT NULL,
            currency VARCHAR(3) NOT NULL,
            payment_method VARCHAR,
            payment_method_variant VARCHAR,
            direction VARCHAR, -- 'inflow' or 'outflow'
            report_source VARCHAR,
            raw_row_id UUID,
            extra JSON
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS adyen_events (
            id UUID PRIMARY KEY,
            provider VARCHAR DEFAULT 'adyen',
            provider_event_type VARCHAR NOT NULL,
            psp_reference VARCHAR,
            merchant_reference VARCHAR,
            event_datetime TIMESTAMP NOT NULL,
            booking_datetime TIMESTAMP,
            batch_id VARCHAR,
            payout_id VARCHAR,
            gross_amount DOUBLE NOT NULL,
            fee_amount DOUBLE DEFAULT 0,
            net_amount DOUBLE NOT NULL,
            currency VARCHAR(3) NOT NULL,
            payment_method VARCHAR,
            payment_method_variant VARCHAR,
            direction VARCHAR, -- 'inflow' or 'outflow'
            report_source VARCHAR,
            raw_row_id UUID,
            extra JSON
        )
    """)
    
    # ============================================
    # RECONCILIATION EXCEPTION TABLES
    # ============================================
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reconciliation_exceptions_stripe (
            id UUID PRIMARY KEY,
            exception_type VARCHAR NOT NULL, -- 'missing_transaction', 'amount_mismatch', 'fee_mismatch', etc.
            event_id UUID,
            reference VARCHAR,
            expected_amount DOUBLE,
            actual_amount DOUBLE,
            difference DOUBLE,
            details JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reconciliation_exceptions_adyen (
            id UUID PRIMARY KEY,
            exception_type VARCHAR NOT NULL,
            event_id UUID,
            reference VARCHAR,
            batch_id VARCHAR,
            expected_amount DOUBLE,
            actual_amount DOUBLE,
            difference DOUBLE,
            details JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # ============================================
    # INDEXES for performance
    # ============================================
    
    conn.execute("CREATE INDEX IF NOT EXISTS idx_stripe_events_reference ON stripe_events(psp_reference)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_stripe_events_merchant_ref ON stripe_events(merchant_reference)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_stripe_events_payout ON stripe_events(payout_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_stripe_events_date ON stripe_events(event_datetime)")
    
    conn.execute("CREATE INDEX IF NOT EXISTS idx_adyen_events_reference ON adyen_events(psp_reference)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_adyen_events_merchant_ref ON adyen_events(merchant_reference)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_adyen_events_batch ON adyen_events(batch_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_adyen_events_date ON adyen_events(event_datetime)")
    
    conn.commit()
    return conn
