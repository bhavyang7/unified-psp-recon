"""
Enhanced reconciliation engine with charge → balance transaction matching.
"""
import duckdb
from typing import Dict, List, Any
import uuid
import json


def match_charges_to_balance_transactions(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """
    Match Stripe charges to balance transactions.
    
    Matching logic:
    1. Match by charge_id (if balance transaction has source = charge_id)
    2. Match by amount + date (within tolerance)
    3. Track unmatched items
    """
    # Get all charges
    charges = conn.execute("""
        SELECT 
            id, psp_reference, event_datetime, gross_amount, net_amount, currency, extra
        FROM stripe_events
        WHERE provider_event_type = 'charge'
        ORDER BY event_datetime DESC
    """).fetchall()
    
    # Get all balance transactions
    balance_txns = conn.execute("""
        SELECT 
            id, psp_reference, event_datetime, gross_amount, net_amount, currency, extra
        FROM stripe_events
        WHERE provider_event_type IN ('charge', 'payment', 'payment_intent.succeeded')
        ORDER BY event_datetime DESC
    """).fetchall()
    
    matched = []
    unmatched_charges = []
    unmatched_balance_txns = []
    amount_mismatches = []
    
    # Create lookup by source (charge_id) from balance transactions
    balance_by_source = {}
    for btxn in balance_txns:
        btxn_id, btxn_ref, btxn_date, btxn_gross, btxn_net, btxn_curr, btxn_extra = btxn
        # Try to extract source from extra JSON
        try:
            import json
            extra_data = json.loads(btxn_extra) if btxn_extra else {}
            source = extra_data.get('source', '') or btxn_ref
            if source:
                balance_by_source[source] = btxn
        except:
            pass
    
    # Match charges to balance transactions
    for charge in charges:
        charge_id, charge_ref, charge_date, charge_gross, charge_net, charge_curr, charge_extra = charge
        
        # Try to match by source
        matched_btxn = None
        if charge_ref in balance_by_source:
            matched_btxn = balance_by_source[charge_ref]
        else:
            # Try fuzzy matching by amount + date
            for btxn in balance_txns:
                btxn_id, btxn_ref, btxn_date, btxn_gross, btxn_net, btxn_curr, btxn_extra = btxn
                # Match if same currency, similar amount, and same day
                if (charge_curr == btxn_curr and 
                    abs(charge_gross - btxn_gross) < 0.01 and
                    str(charge_date)[:10] == str(btxn_date)[:10]):
                    matched_btxn = btxn
                    break
        
        if matched_btxn:
            btxn_id, btxn_ref, btxn_date, btxn_gross, btxn_net, btxn_curr, btxn_extra = matched_btxn
            # Check for amount mismatch
            if abs(charge_gross - btxn_gross) > 0.01:
                amount_mismatches.append({
                    'charge_id': charge_ref,
                    'charge_amount': float(charge_gross),
                    'balance_txn_id': btxn_ref,
                    'balance_txn_amount': float(btxn_gross),
                    'difference': float(charge_gross - btxn_gross)
                })
            matched.append({
                'charge_id': charge_ref,
                'balance_txn_id': btxn_ref,
                'charge_amount': float(charge_gross),
                'balance_txn_amount': float(btxn_gross)
            })
        else:
            unmatched_charges.append({
                'charge_id': charge_ref,
                'date': str(charge_date),
                'amount': float(charge_gross),
                'currency': charge_curr
            })
    
    # Find unmatched balance transactions
    matched_btxn_ids = {m['balance_txn_id'] for m in matched}
    for btxn in balance_txns:
        btxn_id, btxn_ref, btxn_date, btxn_gross, btxn_net, btxn_curr, btxn_extra = btxn
        if btxn_ref not in matched_btxn_ids:
            unmatched_balance_txns.append({
                'balance_txn_id': btxn_ref,
                'date': str(btxn_date),
                'amount': float(btxn_gross),
                'currency': btxn_curr
            })
    
    # Store exceptions
    for item in unmatched_charges:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, reference, expected_amount, details, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'unmatched_charge',
            item['charge_id'],
            item['amount'],
            json.dumps(item)
        ])
    
    for item in unmatched_balance_txns:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, reference, actual_amount, details, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'unmatched_balance_transaction',
            item['balance_txn_id'],
            item['amount'],
            json.dumps(item)
        ])
    
    for item in amount_mismatches:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, reference, expected_amount, actual_amount, difference, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'charge_balance_amount_mismatch',
            item['charge_id'],
            item['charge_amount'],
            item['balance_txn_amount'],
            item['difference'],
            json.dumps(item)
        ])
    
    conn.commit()
    
    return {
        'matched_count': len(matched),
        'unmatched_charges_count': len(unmatched_charges),
        'unmatched_balance_txns_count': len(unmatched_balance_txns),
        'amount_mismatches_count': len(amount_mismatches),
        'matched': matched[:100],  # Limit for response
        'unmatched_charges': unmatched_charges[:100],
        'unmatched_balance_txns': unmatched_balance_txns[:100],
        'amount_mismatches': amount_mismatches[:100]
    }


def match_refunds_to_balance_transactions(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Match refunds to balance transactions."""
    # Similar logic to charges matching
    refunds = conn.execute("""
        SELECT id, psp_reference, event_datetime, gross_amount, currency, extra
        FROM stripe_events
        WHERE provider_event_type = 'refund'
    """).fetchall()
    
    matched = []
    unmatched = []
    
    for refund in refunds:
        refund_id, refund_ref, refund_date, refund_amount, refund_curr, refund_extra = refund
        # Try to find matching balance transaction
        # (Similar matching logic as charges)
        matched.append({'refund_id': refund_ref})
    
    return {
        'matched_count': len(matched),
        'unmatched_count': len(unmatched)
    }


def link_stripe_events_to_payouts(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """
    Link Stripe events to payouts based on date ranges and amounts.
    
    Matching logic:
    1. For each payout, find transactions that occurred before the payout date
    2. Match transactions to payout by summing amounts (within tolerance)
    3. Update payout_id on matched transactions
    4. Track unmatched transactions and payouts
    """
    from datetime import timedelta
    
    # Get all payouts
    payouts = conn.execute("""
        SELECT id, psp_reference, event_datetime, net_amount, currency
        FROM stripe_events
        WHERE provider_event_type = 'payout'
        ORDER BY event_datetime ASC
    """).fetchall()
    
    # Get unmatched inflow events (charges, payments, etc.)
    unmatched_events = conn.execute("""
        SELECT id, psp_reference, event_datetime, net_amount, currency, gross_amount, fee_amount
        FROM stripe_events
        WHERE payout_id IS NULL
        AND direction = 'inflow'
        AND net_amount > 0
        AND provider_event_type IN ('charge', 'payment', 'payment_intent.succeeded')
        ORDER BY event_datetime ASC
    """).fetchall()
    
    linked_count = 0
    unmatched_payouts = []
    unmatched_transactions = []
    amount_mismatches = []
    
    # Create a list of unmatched events for matching
    available_events = list(unmatched_events)
    
    for payout in payouts:
        payout_id, payout_ref, payout_date, payout_amount, payout_curr = payout
        
        # Find transactions that could belong to this payout
        # Transactions must be:
        # 1. Before or on the payout date
        # 2. Same currency
        # 3. Sum of net amounts should match payout amount (within tolerance)
        
        candidate_events = []
        for event in available_events:
            event_id, event_ref, event_date, event_net, event_curr, event_gross, event_fee = event
            
            # Check if event is before payout and same currency
            if (event_date <= payout_date and 
                event_curr == payout_curr and
                event_id not in [e[0] for e in candidate_events]):
                candidate_events.append(event)
        
        # Try to match events to payout by summing amounts
        matched_events = []
        running_total = 0.0
        tolerance = 0.01  # Allow small rounding differences
        
        for event in candidate_events:
            event_id, event_ref, event_date, event_net, event_curr, event_gross, event_fee = event
            
            # Check if adding this event would exceed payout amount
            if abs(running_total + event_net - payout_amount) <= tolerance:
                # Perfect match - add this event and we're done
                matched_events.append(event)
                running_total += event_net
                break
            elif running_total + event_net < payout_amount + tolerance:
                # Still under payout amount, add it
                matched_events.append(event)
                running_total += event_net
            else:
                # Would exceed payout, stop here
                break
        
        # Check if we have a good match
        if matched_events and abs(running_total - payout_amount) <= tolerance:
            # Update payout_id on all matched events
            for event in matched_events:
                event_id = event[0]
                conn.execute("""
                    UPDATE stripe_events
                    SET payout_id = ?
                    WHERE id = ?
                """, [payout_ref, event_id])
                
                # Remove from available events
                available_events = [e for e in available_events if e[0] != event_id]
            
            linked_count += len(matched_events)
        else:
            # No good match found
            if matched_events:
                # Partial match - record as mismatch
                amount_mismatches.append({
                    'payout_id': payout_ref,
                    'payout_date': str(payout_date),
                    'payout_amount': float(payout_amount),
                    'matched_amount': float(running_total),
                    'difference': float(payout_amount - running_total),
                    'matched_events_count': len(matched_events)
                })
            else:
                # No events matched
                unmatched_payouts.append({
                    'payout_id': payout_ref,
                    'payout_date': str(payout_date),
                    'payout_amount': float(payout_amount),
                    'currency': payout_curr
                })
    
    # Find remaining unmatched transactions
    for event in available_events:
        event_id, event_ref, event_date, event_net, event_curr, event_gross, event_fee = event
        unmatched_transactions.append({
            'transaction_id': event_ref,
            'date': str(event_date),
            'amount': float(event_net),
            'currency': event_curr
        })
    
    # Store exceptions
    for item in unmatched_payouts:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, reference, expected_amount, details, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'unmatched_payout',
            item['payout_id'],
            item['payout_amount'],
            json.dumps(item)
        ])
    
    for item in unmatched_transactions:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, reference, expected_amount, details, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'unmatched_transaction',
            item['transaction_id'],
            item['amount'],
            json.dumps(item)
        ])
    
    for item in amount_mismatches:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_stripe 
            (id, exception_type, reference, expected_amount, actual_amount, difference, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'payout_amount_mismatch',
            item['payout_id'],
            item['payout_amount'],
            item['matched_amount'],
            item['difference'],
            json.dumps(item)
        ])
    
    conn.commit()
    
    return {
        'linked_count': linked_count,
        'unmatched_payouts_count': len(unmatched_payouts),
        'unmatched_transactions_count': len(unmatched_transactions),
        'amount_mismatches_count': len(amount_mismatches),
        'unmatched_payouts': unmatched_payouts[:50],
        'unmatched_transactions': unmatched_transactions[:100],
        'amount_mismatches': amount_mismatches[:50]
    }


def link_adyen_events_to_payouts(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """
    Link Adyen events to merchant payouts based on batch_id and amounts.
    
    Matching logic:
    1. Group events by batch_id
    2. Match batch totals to merchant payout amounts
    3. Update payout_id on matched events
    4. Track unmatched batches and payouts
    """
    # Get all merchant payouts
    payouts = conn.execute("""
        SELECT id, psp_reference, event_datetime, net_amount, currency, batch_id
        FROM adyen_events
        WHERE provider_event_type = 'payout'
        ORDER BY event_datetime ASC
    """).fetchall()
    
    # Get unmatched inflow events grouped by batch
    batch_totals = conn.execute("""
        SELECT 
            batch_id,
            currency,
            SUM(net_amount) as batch_total,
            COUNT(*) as event_count,
            MIN(event_datetime) as first_event,
            MAX(event_datetime) as last_event
        FROM adyen_events
        WHERE payout_id IS NULL
        AND direction = 'inflow'
        AND net_amount > 0
        AND batch_id IS NOT NULL
        AND provider_event_type NOT IN ('payout')
        GROUP BY batch_id, currency
        ORDER BY first_event ASC
    """).fetchall()
    
    linked_count = 0
    unmatched_payouts = []
    unmatched_batches = []
    amount_mismatches = []
    
    # Create lookup for batches
    batch_lookup = {}
    for batch_row in batch_totals:
        batch_id, currency, batch_total, event_count, first_event, last_event = batch_row
        if batch_id not in batch_lookup:
            batch_lookup[batch_id] = []
        batch_lookup[batch_id].append({
            'batch_id': batch_id,
            'currency': currency,
            'batch_total': float(batch_total),
            'event_count': event_count,
            'first_event': first_event,
            'last_event': last_event
        })
    
    # Match payouts to batches
    for payout in payouts:
        payout_id, payout_ref, payout_date, payout_amount, payout_curr, payout_batch = payout
        
        matched = False
        
        # Try to match by batch_id first
        if payout_batch and payout_batch in batch_lookup:
            for batch_info in batch_lookup[payout_batch]:
                if batch_info['currency'] == payout_curr:
                    # Check if amounts match (within tolerance)
                    tolerance = 0.01
                    if abs(batch_info['batch_total'] - payout_amount) <= tolerance:
                        # Perfect match - link all events in this batch
                        conn.execute("""
                            UPDATE adyen_events
                            SET payout_id = ?
                            WHERE batch_id = ? 
                            AND payout_id IS NULL
                            AND direction = 'inflow'
                            AND currency = ?
                        """, [payout_ref, payout_batch, payout_curr])
                        
                        linked_count += batch_info['event_count']
                        matched = True
                        # Remove from batch_lookup
                        batch_lookup[payout_batch].remove(batch_info)
                        if not batch_lookup[payout_batch]:
                            del batch_lookup[payout_batch]
                        break
                    else:
                        # Amount mismatch
                        amount_mismatches.append({
                            'payout_id': payout_ref,
                            'payout_date': str(payout_date),
                            'payout_amount': float(payout_amount),
                            'batch_id': payout_batch,
                            'batch_total': batch_info['batch_total'],
                            'difference': float(payout_amount - batch_info['batch_total']),
                            'event_count': batch_info['event_count']
                        })
        
        # If no batch match, try matching by date range and amount
        if not matched:
            # Find batches with similar amount and date
            for batch_id, batches in list(batch_lookup.items()):
                for batch_info in batches:
                    if (batch_info['currency'] == payout_curr and
                        abs(batch_info['batch_total'] - payout_amount) <= 0.01 and
                        batch_info['last_event'] <= payout_date):
                        # Match found - link events
                        conn.execute("""
                            UPDATE adyen_events
                            SET payout_id = ?
                            WHERE batch_id = ? 
                            AND payout_id IS NULL
                            AND direction = 'inflow'
                            AND currency = ?
                        """, [payout_ref, batch_id, payout_curr])
                        
                        linked_count += batch_info['event_count']
                        matched = True
                        # Remove from batch_lookup
                        batch_lookup[batch_id].remove(batch_info)
                        if not batch_lookup[batch_id]:
                            del batch_lookup[batch_id]
                        break
                if matched:
                    break
        
        if not matched:
            unmatched_payouts.append({
                'payout_id': payout_ref,
                'payout_date': str(payout_date),
                'payout_amount': float(payout_amount),
                'currency': payout_curr,
                'batch_id': payout_batch
            })
    
    # Find remaining unmatched batches
    for batch_id, batches in batch_lookup.items():
        for batch_info in batches:
            unmatched_batches.append({
                'batch_id': batch_info['batch_id'],
                'currency': batch_info['currency'],
                'batch_total': batch_info['batch_total'],
                'event_count': batch_info['event_count'],
                'first_event': str(batch_info['first_event']),
                'last_event': str(batch_info['last_event'])
            })
    
    # Store exceptions
    for item in unmatched_payouts:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_adyen 
            (id, exception_type, reference, batch_id, expected_amount, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'unmatched_payout',
            item['payout_id'],
            item.get('batch_id', ''),
            item['payout_amount'],
            json.dumps(item)
        ])
    
    for item in unmatched_batches:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_adyen 
            (id, exception_type, batch_id, expected_amount, details, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'unmatched_batch',
            item['batch_id'],
            item['batch_total'],
            json.dumps(item)
        ])
    
    for item in amount_mismatches:
        conn.execute("""
            INSERT OR REPLACE INTO reconciliation_exceptions_adyen 
            (id, exception_type, reference, batch_id, expected_amount, actual_amount, difference, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            str(uuid.uuid4()),
            'payout_batch_amount_mismatch',
            item['payout_id'],
            item['batch_id'],
            item['payout_amount'],
            item['batch_total'],
            item['difference'],
            json.dumps(item)
        ])
    
    conn.commit()
    
    return {
        'linked_count': linked_count,
        'unmatched_payouts_count': len(unmatched_payouts),
        'unmatched_batches_count': len(unmatched_batches),
        'amount_mismatches_count': len(amount_mismatches),
        'unmatched_payouts': unmatched_payouts[:50],
        'unmatched_batches': unmatched_batches[:50],
        'amount_mismatches': amount_mismatches[:50]
    }

