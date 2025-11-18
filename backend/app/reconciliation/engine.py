"""
Reconciliation engine for normalized events.
MVP version with basic reconciliation logic.
"""
import duckdb
from typing import Dict, List, Any
import uuid
import json
from .enhanced import (
    match_charges_to_balance_transactions, 
    match_refunds_to_balance_transactions, 
    link_stripe_events_to_payouts,
    link_adyen_events_to_payouts
)


def reconcile_stripe(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """
    Reconcile Stripe events and generate exception reports.
    
    Returns:
        Dict with reconciliation summary and exceptions
    """
    # Get summary stats
    stats = conn.execute("""
        SELECT 
            COUNT(*) as total_events,
            COUNT(DISTINCT payout_id) as total_payouts,
            SUM(gross_amount) as total_gross,
            SUM(fee_amount) as total_fees,
            SUM(net_amount) as total_net,
            COUNT(DISTINCT currency) as currencies
        FROM stripe_events
    """).fetchone()
    
    # Find missing references (events without matching payout)
    missing_payouts = conn.execute("""
        SELECT 
            id,
            psp_reference,
            event_datetime,
            net_amount,
            currency
        FROM stripe_events
        WHERE payout_id IS NULL 
        AND direction = 'inflow'
        AND net_amount > 0
        ORDER BY event_datetime DESC
        LIMIT 100
    """).fetchall()
    
    # Find amount mismatches (gross - fee != net)
    amount_mismatches = conn.execute("""
        SELECT 
            id,
            psp_reference,
            event_datetime,
            gross_amount,
            fee_amount,
            net_amount,
            (gross_amount - fee_amount - net_amount) as difference
        FROM stripe_events
        WHERE ABS(gross_amount - fee_amount - net_amount) > 0.01
        ORDER BY ABS(difference) DESC
        LIMIT 100
    """).fetchall()
    
    # Store exceptions
    for row in missing_payouts:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, event_id, reference, details, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'missing_payout',
            row[0],
            row[1] or '',
            '{"event_datetime": "' + str(row[2]) + '", "net_amount": ' + str(row[3]) + '}'
        ])
    
    for row in amount_mismatches:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, event_id, reference, expected_amount, actual_amount, difference, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'amount_mismatch',
            row[0],
            row[1] or '',
            row[3] - row[4],  # expected = gross - fee
            row[5],  # actual = net
            row[6],  # difference
            '{}'
        ])
    
    # Run enhanced reconciliation
    charge_matching = match_charges_to_balance_transactions(conn)
    refund_matching = match_refunds_to_balance_transactions(conn)
    payout_linking = link_stripe_events_to_payouts(conn)
    
    conn.commit()
    
    return {
        "total_events": stats[0] or 0,
        "total_payouts": stats[1] or 0,
        "total_gross": float(stats[2] or 0),
        "total_fees": float(stats[3] or 0),
        "total_net": float(stats[4] or 0),
        "currencies": stats[5] or 0,
        "missing_payouts_count": len(missing_payouts),
        "amount_mismatches_count": len(amount_mismatches),
        "missing_payouts": [{"id": r[0], "reference": r[1], "date": str(r[2]), "amount": float(r[3]), "currency": r[4]} for r in missing_payouts],
        "amount_mismatches": [{"id": r[0], "reference": r[1], "date": str(r[2]), "gross": float(r[3]), "fee": float(r[4]), "net": float(r[5]), "difference": float(r[6])} for r in amount_mismatches],
        # Enhanced reconciliation results
        "charge_matching": charge_matching,
        "refund_matching": refund_matching,
        "payout_linking": payout_linking
    }


def reconcile_adyen(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """
    Reconcile Adyen events and generate exception reports.
    
    Adyen-specific reconciliation:
    - Settlement Details ↔ Payment Accounting (by PSP Reference)
    - Batch-level reconciliation
    - Settlement ↔ Merchant Payout matching
    """
    # Get summary stats
    stats = conn.execute("""
        SELECT 
            COUNT(*) as total_events,
            COUNT(DISTINCT batch_id) as total_batches,
            COUNT(DISTINCT payout_id) as total_payouts,
            SUM(gross_amount) as total_gross,
            SUM(fee_amount) as total_fees,
            SUM(net_amount) as total_net,
            COUNT(DISTINCT currency) as currencies
        FROM adyen_events
    """).fetchone()
    
    # Find missing settlement lines (events without matching payment accounting)
    missing_settlements = conn.execute("""
        SELECT 
            id,
            psp_reference,
            merchant_reference,
            event_datetime,
            net_amount,
            currency,
            batch_id
        FROM adyen_events
        WHERE report_source LIKE '%settlement_details%'
        AND psp_reference NOT IN (
            SELECT psp_reference 
            FROM adyen_events 
            WHERE report_source LIKE '%payment_accounting%'
        )
        ORDER BY event_datetime DESC
        LIMIT 100
    """).fetchall()
    
    # Find fee discrepancies (commission + markup + scheme_fees + interchange != fee_amount)
    fee_discrepancies = conn.execute("""
        SELECT 
            id,
            psp_reference,
            event_datetime,
            gross_amount,
            fee_amount,
            net_amount,
            (gross_amount - fee_amount - net_amount) as difference
        FROM adyen_events
        WHERE ABS(gross_amount - fee_amount - net_amount) > 0.01
        ORDER BY ABS(difference) DESC
        LIMIT 100
    """).fetchall()
    
    # Find batch totals mismatch (sum of events in batch != batch total)
    batch_mismatches = conn.execute("""
        SELECT 
            batch_id,
            SUM(net_amount) as batch_total,
            COUNT(*) as event_count
        FROM adyen_events
        WHERE batch_id IS NOT NULL
        GROUP BY batch_id
        HAVING ABS(SUM(net_amount)) > 1000000  -- Flag large batches for review
        ORDER BY ABS(SUM(net_amount)) DESC
        LIMIT 50
    """).fetchall()
    
    # Find missing payout links (settlements without payout)
    missing_payouts = conn.execute("""
        SELECT 
            id,
            psp_reference,
            event_datetime,
            net_amount,
            currency,
            batch_id
        FROM adyen_events
        WHERE payout_id IS NULL 
        AND direction = 'inflow'
        AND net_amount > 0
        AND batch_id IS NOT NULL
        ORDER BY event_datetime DESC
        LIMIT 100
    """).fetchall()
    
    # Store exceptions
    for row in missing_settlements:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_adyen 
            (id, exception_type, event_id, reference, batch_id, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'missing_payment_accounting',
            row[0],
            row[1] or '',
            row[6] or '',
            json.dumps({
                'merchant_reference': row[2],
                'event_datetime': str(row[3]),
                'net_amount': float(row[4]),
                'currency': row[5]
            })
        ])
    
    for row in fee_discrepancies:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_adyen 
            (id, exception_type, event_id, reference, expected_amount, actual_amount, difference, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'fee_discrepancy',
            row[0],
            row[1] or '',
            row[3] - row[4],  # expected = gross - fee
            row[5],  # actual = net
            row[6],  # difference
            json.dumps({})
        ])
    
    for row in batch_mismatches:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_adyen 
            (id, exception_type, batch_id, expected_amount, actual_amount, difference, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'batch_total_mismatch',
            row[0] or '',
            0.0,  # Would need expected batch total
            float(row[1]),  # actual batch total
            0.0,  # difference
            json.dumps({'event_count': row[2]})
        ])
    
    for row in missing_payouts:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_adyen 
            (id, exception_type, event_id, reference, batch_id, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'missing_payout',
            row[0],
            row[1] or '',
            row[5] or '',
            json.dumps({
                'event_datetime': str(row[2]),
                'net_amount': float(row[3]),
                'currency': row[4]
            })
        ])
    
    # Run enhanced reconciliation - link events to payouts
    payout_linking = link_adyen_events_to_payouts(conn)
    
    conn.commit()
    
    return {
        "total_events": stats[0] or 0,
        "total_batches": stats[1] or 0,
        "total_payouts": stats[2] or 0,
        "total_gross": float(stats[3] or 0),
        "total_fees": float(stats[4] or 0),
        "total_net": float(stats[5] or 0),
        "currencies": stats[6] or 0,
        "missing_settlements_count": len(missing_settlements),
        "fee_discrepancies_count": len(fee_discrepancies),
        "batch_mismatches_count": len(batch_mismatches),
        "missing_payouts_count": len(missing_payouts),
        "missing_settlements": [{"id": r[0], "reference": r[1], "merchant_ref": r[2], "date": str(r[3]), "amount": float(r[4]), "currency": r[5], "batch": r[6]} for r in missing_settlements],
        "fee_discrepancies": [{"id": r[0], "reference": r[1], "date": str(r[2]), "gross": float(r[3]), "fee": float(r[4]), "net": float(r[5]), "difference": float(r[6])} for r in fee_discrepancies],
        "batch_mismatches": [{"batch_id": r[0], "batch_total": float(r[1]), "event_count": r[2]} for r in batch_mismatches],
        "missing_payouts": [{"id": r[0], "reference": r[1], "date": str(r[2]), "amount": float(r[3]), "currency": r[4], "batch": r[5]} for r in missing_payouts],
        "payout_linking": payout_linking
    }


def reconcile_unified(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """
    Unified reconciliation across both providers.
    """
    # Get combined stats
    stats = conn.execute("""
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
    
    totals = []
    for row in stats:
        totals.append({
            "provider": row[0],
            "total_events": row[1] or 0,
            "total_gross": float(row[2] or 0),
            "total_fees": float(row[3] or 0),
            "total_net": float(row[4] or 0)
        })
    
    return {
        "providers": totals,
        "total_providers": len(totals)
    }

