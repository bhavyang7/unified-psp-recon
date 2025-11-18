"""
Advanced analytics endpoints for reconciliation insights.
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import duckdb
from app.db import get_db

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
async def get_analytics_overview(provider: Optional[str] = None):
    """Get high-level analytics overview."""
    conn = get_db()
    
    try:
        # Determine which tables to query
        if provider == "stripe":
            events_table = "stripe_events"
        elif provider == "adyen":
            events_table = "adyen_events"
        else:
            # Unified - combine both
            return _get_unified_overview(conn)
        
        return _get_provider_overview(conn, events_table, provider or "all")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _get_provider_overview(conn: duckdb.DuckDBPyConnection, table: str, provider: str) -> Dict:
    """Get overview for a single provider."""
    # Total metrics
    totals = conn.execute(f"""
        SELECT 
            COUNT(*) as total_events,
            SUM(gross_amount) as total_gross,
            SUM(fee_amount) as total_fees,
            SUM(net_amount) as total_net,
            COUNT(DISTINCT currency) as currencies,
            COUNT(DISTINCT DATE(event_datetime)) as active_days,
            MIN(event_datetime) as first_event,
            MAX(event_datetime) as last_event
        FROM {table}
    """).fetchone()
    
    # Event type breakdown
    event_types = conn.execute(f"""
        SELECT 
            provider_event_type,
            COUNT(*) as count,
            SUM(gross_amount) as total_gross,
            SUM(fee_amount) as total_fees,
            SUM(net_amount) as total_net
        FROM {table}
        GROUP BY provider_event_type
        ORDER BY count DESC
    """).fetchall()
    
    # Direction breakdown
    direction_stats = conn.execute(f"""
        SELECT 
            direction,
            COUNT(*) as count,
            SUM(ABS(net_amount)) as total_amount
        FROM {table}
        WHERE direction IS NOT NULL
        GROUP BY direction
    """).fetchall()
    
    # Currency breakdown
    currency_stats = conn.execute(f"""
        SELECT 
            currency,
            COUNT(*) as count,
            SUM(gross_amount) as total_gross,
            SUM(net_amount) as total_net
        FROM {table}
        GROUP BY currency
        ORDER BY total_net DESC
    """).fetchall()
    
    return {
        "provider": provider,
        "totals": {
            "total_events": totals[0] or 0,
            "total_gross": float(totals[1] or 0),
            "total_fees": float(totals[2] or 0),
            "total_net": float(totals[3] or 0),
            "currencies": totals[4] or 0,
            "active_days": totals[5] or 0,
            "first_event": str(totals[6]) if totals[6] else None,
            "last_event": str(totals[7]) if totals[7] else None
        },
        "event_types": [
            {
                "type": row[0],
                "count": row[1],
                "total_gross": float(row[2] or 0),
                "total_fees": float(row[3] or 0),
                "total_net": float(row[4] or 0)
            }
            for row in event_types
        ],
        "direction_breakdown": [
            {"direction": row[0], "count": row[1], "total_amount": float(row[2] or 0)}
            for row in direction_stats
        ],
        "currency_breakdown": [
            {
                "currency": row[0],
                "count": row[1],
                "total_gross": float(row[2] or 0),
                "total_net": float(row[3] or 0)
            }
            for row in currency_stats
        ]
    }


def _get_unified_overview(conn: duckdb.DuckDBPyConnection) -> Dict:
    """Get unified overview combining both providers."""
    # Combined totals
    combined = conn.execute("""
        SELECT 
            'stripe' as provider,
            COUNT(*) as total_events,
            SUM(gross_amount) as total_gross,
            SUM(fee_amount) as total_fees,
            SUM(net_amount) as total_net
        FROM stripe_events
        UNION ALL
        SELECT 
            'adyen' as provider,
            COUNT(*) as total_events,
            SUM(gross_amount) as total_gross,
            SUM(fee_amount) as total_fees,
            SUM(net_amount) as total_net
        FROM adyen_events
    """).fetchall()
    
    providers_data = []
    for row in combined:
        providers_data.append({
            "provider": row[0],
            "total_events": row[1] or 0,
            "total_gross": float(row[2] or 0),
            "total_fees": float(row[3] or 0),
            "total_net": float(row[4] or 0)
        })
    
    # Overall totals
    overall = {
        "total_events": sum(p["total_events"] for p in providers_data),
        "total_gross": sum(p["total_gross"] for p in providers_data),
        "total_fees": sum(p["total_fees"] for p in providers_data),
        "total_net": sum(p["total_net"] for p in providers_data)
    }
    
    return {
        "provider": "unified",
        "overall": overall,
        "providers": providers_data
    }


@router.get("/time-series")
async def get_time_series(
    provider: Optional[str] = None,
    granularity: str = "day",  # day, week, month
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """Get time series data for revenue, fees, and transaction volume."""
    conn = get_db()
    
    # Default to last 30 days if not specified
    if not end_date:
        end_date = datetime.now().strftime('%Y-%m-%d')
    if not start_date:
        if granularity == "day":
            start = datetime.now() - timedelta(days=30)
        elif granularity == "week":
            start = datetime.now() - timedelta(days=90)
        else:  # month
            start = datetime.now() - timedelta(days=365)
        start_date = start.strftime('%Y-%m-%d')
    
    # Determine date grouping
    if granularity == "day":
        date_format = "DATE(event_datetime)"
        date_group = "DATE(event_datetime)"
    elif granularity == "week":
        date_format = "DATE_TRUNC('week', event_datetime)"
        date_group = "DATE_TRUNC('week', event_datetime)"
    else:  # month
        date_format = "DATE_TRUNC('month', event_datetime)"
        date_group = "DATE_TRUNC('month', event_datetime)"
    
    try:
        if provider == "stripe":
            query = f"""
                SELECT 
                    {date_format} as date,
                    COUNT(*) as event_count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net
                FROM stripe_events
                WHERE DATE(event_datetime) >= ? AND DATE(event_datetime) <= ?
                GROUP BY {date_group}
                ORDER BY date ASC
            """
            results = conn.execute(query, [start_date, end_date]).fetchall()
        elif provider == "adyen":
            query = f"""
                SELECT 
                    {date_format} as date,
                    COUNT(*) as event_count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net
                FROM adyen_events
                WHERE DATE(event_datetime) >= ? AND DATE(event_datetime) <= ?
                GROUP BY {date_group}
                ORDER BY date ASC
            """
            results = conn.execute(query, [start_date, end_date]).fetchall()
        else:
            # Unified - combine both
            query = f"""
                SELECT 
                    {date_format} as date,
                    'stripe' as provider,
                    COUNT(*) as event_count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net
                FROM stripe_events
                WHERE DATE(event_datetime) >= ? AND DATE(event_datetime) <= ?
                GROUP BY {date_group}
                UNION ALL
                SELECT 
                    {date_format} as date,
                    'adyen' as provider,
                    COUNT(*) as event_count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net
                FROM adyen_events
                WHERE DATE(event_datetime) >= ? AND DATE(event_datetime) <= ?
                GROUP BY {date_group}
                ORDER BY date ASC
            """
            results = conn.execute(query, [start_date, end_date, start_date, end_date]).fetchall()
        
        if provider == "unified" or not provider:
            # Group by date and sum across providers
            date_map = {}
            for row in results:
                date_str = str(row[0])
                if date_str not in date_map:
                    date_map[date_str] = {
                        "date": date_str,
                        "event_count": 0,
                        "total_gross": 0.0,
                        "total_fees": 0.0,
                        "total_net": 0.0
                    }
                date_map[date_str]["event_count"] += row[2] or 0
                date_map[date_str]["total_gross"] += float(row[3] or 0)
                date_map[date_str]["total_fees"] += float(row[4] or 0)
                date_map[date_str]["total_net"] += float(row[5] or 0)
            return {"data": list(date_map.values()), "granularity": granularity}
        else:
            return {
                "data": [
                    {
                        "date": str(row[0]),
                        "event_count": row[1] or 0,
                        "total_gross": float(row[2] or 0),
                        "total_fees": float(row[3] or 0),
                        "total_net": float(row[4] or 0)
                    }
                    for row in results
                ],
                "granularity": granularity
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/payment-methods")
async def get_payment_method_analytics(provider: Optional[str] = None):
    """Get analytics by payment method."""
    conn = get_db()
    
    try:
        if provider == "stripe":
            results = conn.execute("""
                SELECT 
                    payment_method,
                    COUNT(*) as count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net,
                    AVG(fee_amount / NULLIF(gross_amount, 0)) * 100 as avg_fee_rate
                FROM stripe_events
                WHERE payment_method IS NOT NULL
                GROUP BY payment_method
                ORDER BY total_net DESC
            """).fetchall()
        elif provider == "adyen":
            results = conn.execute("""
                SELECT 
                    payment_method,
                    COUNT(*) as count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net,
                    AVG(fee_amount / NULLIF(gross_amount, 0)) * 100 as avg_fee_rate
                FROM adyen_events
                WHERE payment_method IS NOT NULL
                GROUP BY payment_method
                ORDER BY total_net DESC
            """).fetchall()
        else:
            # Unified
            results = conn.execute("""
                SELECT 
                    payment_method,
                    'stripe' as provider,
                    COUNT(*) as count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net
                FROM stripe_events
                WHERE payment_method IS NOT NULL
                GROUP BY payment_method
                UNION ALL
                SELECT 
                    payment_method,
                    'adyen' as provider,
                    COUNT(*) as count,
                    SUM(gross_amount) as total_gross,
                    SUM(fee_amount) as total_fees,
                    SUM(net_amount) as total_net
                FROM adyen_events
                WHERE payment_method IS NOT NULL
                GROUP BY payment_method
                ORDER BY total_net DESC
            """).fetchall()
        
        return {
            "data": [
                {
                    "payment_method": row[0] or "Unknown",
                    "provider": row[1] if len(row) > 6 else provider or "all",
                    "count": row[2] if len(row) > 6 else row[1],
                    "total_gross": float(row[3] if len(row) > 6 else row[2] or 0),
                    "total_fees": float(row[4] if len(row) > 6 else row[3] or 0),
                    "total_net": float(row[5] if len(row) > 6 else row[4] or 0),
                    "avg_fee_rate": float(row[6] if len(row) > 6 and row[6] else 0)
                }
                for row in results
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/fees-analysis")
async def get_fees_analysis(provider: Optional[str] = None):
    """Get detailed fee analysis."""
    conn = get_db()
    
    try:
        if provider == "stripe":
            # Fee breakdown by event type
            fee_breakdown = conn.execute("""
                SELECT 
                    provider_event_type,
                    COUNT(*) as count,
                    SUM(fee_amount) as total_fees,
                    AVG(fee_amount) as avg_fee,
                    MIN(fee_amount) as min_fee,
                    MAX(fee_amount) as max_fee,
                    SUM(gross_amount) as total_gross,
                    (SUM(fee_amount) / NULLIF(SUM(gross_amount), 0)) * 100 as fee_rate
                FROM stripe_events
                WHERE fee_amount > 0
                GROUP BY provider_event_type
                ORDER BY total_fees DESC
            """).fetchall()
        elif provider == "adyen":
            fee_breakdown = conn.execute("""
                SELECT 
                    provider_event_type,
                    COUNT(*) as count,
                    SUM(fee_amount) as total_fees,
                    AVG(fee_amount) as avg_fee,
                    MIN(fee_amount) as min_fee,
                    MAX(fee_amount) as max_fee,
                    SUM(gross_amount) as total_gross,
                    (SUM(fee_amount) / NULLIF(SUM(gross_amount), 0)) * 100 as fee_rate
                FROM adyen_events
                WHERE fee_amount > 0
                GROUP BY provider_event_type
                ORDER BY total_fees DESC
            """).fetchall()
        else:
            # Unified
            fee_breakdown = conn.execute("""
                SELECT 
                    provider_event_type,
                    'stripe' as provider,
                    COUNT(*) as count,
                    SUM(fee_amount) as total_fees,
                    AVG(fee_amount) as avg_fee,
                    SUM(gross_amount) as total_gross
                FROM stripe_events
                WHERE fee_amount > 0
                GROUP BY provider_event_type
                UNION ALL
                SELECT 
                    provider_event_type,
                    'adyen' as provider,
                    COUNT(*) as count,
                    SUM(fee_amount) as total_fees,
                    AVG(fee_amount) as avg_fee,
                    SUM(gross_amount) as total_gross
                FROM adyen_events
                WHERE fee_amount > 0
                GROUP BY provider_event_type
                ORDER BY total_fees DESC
            """).fetchall()
        
        return {
            "fee_breakdown": [
                {
                    "event_type": row[0],
                    "provider": row[1] if len(row) > 7 else provider or "all",
                    "count": row[2] if len(row) > 7 else row[1],
                    "total_fees": float(row[3] if len(row) > 7 else row[2] or 0),
                    "avg_fee": float(row[4] if len(row) > 7 else row[3] or 0),
                    "min_fee": float(row[5] if len(row) > 7 and len(row) > 5 else 0),
                    "max_fee": float(row[6] if len(row) > 7 and len(row) > 6 else 0),
                    "total_gross": float(row[7] if len(row) > 7 else row[4] or 0),
                    "fee_rate": float(row[8] if len(row) > 7 and len(row) > 8 else 0)
                }
                for row in fee_breakdown
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/disputes-chargebacks")
async def get_disputes_analytics(provider: Optional[str] = None):
    """Get disputes and chargebacks analysis."""
    conn = get_db()
    
    try:
        if provider == "stripe":
            disputes = conn.execute("""
                SELECT 
                    provider_event_type,
                    COUNT(*) as count,
                    SUM(ABS(net_amount)) as total_amount,
                    AVG(ABS(net_amount)) as avg_amount,
                    currency
                FROM stripe_events
                WHERE provider_event_type IN ('dispute', 'chargeback')
                GROUP BY provider_event_type, currency
                ORDER BY total_amount DESC
            """).fetchall()
        elif provider == "adyen":
            disputes = conn.execute("""
                SELECT 
                    provider_event_type,
                    COUNT(*) as count,
                    SUM(ABS(net_amount)) as total_amount,
                    AVG(ABS(net_amount)) as avg_amount,
                    currency
                FROM adyen_events
                WHERE provider_event_type IN ('dispute', 'chargeback', 'secondchargeback', 'reversed')
                GROUP BY provider_event_type, currency
                ORDER BY total_amount DESC
            """).fetchall()
        else:
            # Unified
            disputes = conn.execute("""
                SELECT 
                    provider_event_type,
                    'stripe' as provider,
                    COUNT(*) as count,
                    SUM(ABS(net_amount)) as total_amount,
                    currency
                FROM stripe_events
                WHERE provider_event_type IN ('dispute', 'chargeback')
                GROUP BY provider_event_type, currency
                UNION ALL
                SELECT 
                    provider_event_type,
                    'adyen' as provider,
                    COUNT(*) as count,
                    SUM(ABS(net_amount)) as total_amount,
                    currency
                FROM adyen_events
                WHERE provider_event_type IN ('dispute', 'chargeback', 'secondchargeback', 'reversed')
                GROUP BY provider_event_type, currency
                ORDER BY total_amount DESC
            """).fetchall()
        
        # Calculate dispute rate
        total_volume = conn.execute("""
            SELECT SUM(gross_amount) 
            FROM stripe_events 
            WHERE direction = 'inflow' AND provider_event_type = 'charge'
        """).fetchone()[0] or 0
        
        total_disputes = sum(float(row[3] if len(row) > 5 else row[2] or 0) for row in disputes)
        dispute_rate = (total_disputes / total_volume * 100) if total_volume > 0 else 0
        
        return {
            "disputes": [
                {
                    "type": row[0],
                    "provider": row[1] if len(row) > 5 else provider or "all",
                    "count": row[2] if len(row) > 5 else row[1],
                    "total_amount": float(row[3] if len(row) > 5 else row[2] or 0),
                    "avg_amount": float(row[4] if len(row) > 5 and len(row) > 4 else 0),
                    "currency": row[5] if len(row) > 5 and len(row) > 5 else row[4] if len(row) > 4 else "USD"
                }
                for row in disputes
            ],
            "dispute_rate": dispute_rate,
            "total_dispute_amount": total_disputes
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/payouts-analysis")
async def get_payouts_analytics(provider: Optional[str] = None):
    """Get payouts analysis."""
    conn = get_db()
    
    try:
        if provider == "stripe":
            payouts = conn.execute("""
                SELECT 
                    DATE(event_datetime) as payout_date,
                    COUNT(*) as payout_count,
                    SUM(net_amount) as total_payout,
                    AVG(net_amount) as avg_payout,
                    currency
                FROM stripe_events
                WHERE provider_event_type = 'payout'
                GROUP BY DATE(event_datetime), currency
                ORDER BY payout_date DESC
            """).fetchall()
        elif provider == "adyen":
            payouts = conn.execute("""
                SELECT 
                    DATE(event_datetime) as payout_date,
                    COUNT(*) as payout_count,
                    SUM(net_amount) as total_payout,
                    AVG(net_amount) as avg_payout,
                    currency,
                    COUNT(DISTINCT batch_id) as batch_count
                FROM adyen_events
                WHERE provider_event_type = 'payout'
                GROUP BY DATE(event_datetime), currency
                ORDER BY payout_date DESC
            """).fetchall()
        else:
            # Unified
            payouts = conn.execute("""
                SELECT 
                    DATE(event_datetime) as payout_date,
                    'stripe' as provider,
                    COUNT(*) as payout_count,
                    SUM(net_amount) as total_payout,
                    currency
                FROM stripe_events
                WHERE provider_event_type = 'payout'
                GROUP BY DATE(event_datetime), currency
                UNION ALL
                SELECT 
                    DATE(event_datetime) as payout_date,
                    'adyen' as provider,
                    COUNT(*) as payout_count,
                    SUM(net_amount) as total_payout,
                    currency
                FROM adyen_events
                WHERE provider_event_type = 'payout'
                GROUP BY DATE(event_datetime), currency
                ORDER BY payout_date DESC
            """).fetchall()
        
        return {
            "payouts": [
                {
                    "date": str(row[0]),
                    "provider": row[1] if len(row) > 5 else provider or "all",
                    "count": row[2] if len(row) > 5 else row[1],
                    "total_amount": float(row[3] if len(row) > 5 else row[2] or 0),
                    "avg_amount": float(row[4] if len(row) > 5 and len(row) > 4 else 0),
                    "currency": row[5] if len(row) > 5 and len(row) > 5 else row[4] if len(row) > 4 else "USD"
                }
                for row in payouts
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/exceptions-summary")
async def get_exceptions_summary(provider: Optional[str] = None):
    """Get summary of reconciliation exceptions."""
    conn = get_db()
    
    try:
        stripe_exceptions = []
        adyen_exceptions = []
        
        # Check if tables exist and have data
        try:
            if provider == "stripe" or not provider:
                stripe_exceptions = conn.execute("""
                    SELECT 
                        exception_type,
                        COUNT(*) as count,
                        SUM(ABS(COALESCE(difference, 0))) as total_difference
                    FROM reconciliation_exceptions_stripe
                    GROUP BY exception_type
                    ORDER BY count DESC
                """).fetchall()
        except Exception:
            # Table might not exist or be empty
            stripe_exceptions = []
        
        try:
            if provider == "adyen" or not provider:
                adyen_exceptions = conn.execute("""
                    SELECT 
                        exception_type,
                        COUNT(*) as count,
                        SUM(ABS(COALESCE(difference, 0))) as total_difference
                    FROM reconciliation_exceptions_adyen
                    GROUP BY exception_type
                    ORDER BY count DESC
                """).fetchall()
        except Exception:
            # Table might not exist or be empty
            adyen_exceptions = []
        
        return {
            "stripe": [
                {"type": row[0], "count": row[1], "total_difference": float(row[2] or 0)}
                for row in stripe_exceptions
            ],
            "adyen": [
                {"type": row[0], "count": row[1], "total_difference": float(row[2] or 0)}
                for row in adyen_exceptions
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

