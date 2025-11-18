"""
CSV report type detection for Stripe and Adyen files.
"""
import csv
import io
from typing import Dict, Optional, Tuple


def detect_report_type(contents: bytes, filename: str) -> Dict[str, str]:
    """
    Detect the provider and report type from CSV content and filename.
    
    Returns:
        {
            "provider": "stripe" | "adyen",
            "report_type": specific report type (e.g., "balance_transactions", "settlement_details")
        }
    """
    filename_lower = filename.lower()
    text = contents.decode('utf-8')
    reader = csv.DictReader(io.StringIO(text))
    headers = [h.lower().strip() for h in reader.fieldnames or []]
    headers_str = ' '.join(headers)
    
    # First check filename patterns
    provider = _detect_provider_from_filename(filename_lower)
    if provider:
        report_type = _detect_stripe_report_type(headers, headers_str) if provider == "stripe" else _detect_adyen_report_type(headers, headers_str)
        if report_type:
            return {"provider": provider, "report_type": report_type}
    
    # If filename doesn't help, check headers
    provider = _detect_provider_from_headers(headers, headers_str)
    if provider:
        report_type = _detect_stripe_report_type(headers, headers_str) if provider == "stripe" else _detect_adyen_report_type(headers, headers_str)
        if report_type:
            return {"provider": provider, "report_type": report_type}
    
    # Default fallback
    if any(h in ['date', 'amount'] for h in headers):
        return {"provider": "stripe", "report_type": "balance_transactions"}
    
    raise ValueError(f"Could not detect report type. Filename: {filename}, Headers: {', '.join(headers[:10])}")


def _detect_provider_from_filename(filename: str) -> Optional[str]:
    """Detect provider from filename."""
    stripe_patterns = [
        "stripe", "balance", "payout", "ending_balance", "reconciliation",
        "itemized", "activity", "fee", "transaction", "summary", "failed"
    ]
    adyen_patterns = ["adyen", "settlement"]
    
    if any(pattern in filename for pattern in stripe_patterns):
        return "stripe"
    elif any(pattern in filename for pattern in adyen_patterns):
        return "adyen"
    return None


def _detect_provider_from_headers(headers: list, headers_str: str) -> Optional[str]:
    """Detect provider from CSV headers."""
    # Stripe indicators
    stripe_indicators = ['charge_id', 'balance_transaction_id', 'payout_id', 'refund_id']
    if any(indicator in headers_str for indicator in stripe_indicators):
        return "stripe"
    
    # Adyen indicators
    adyen_indicators = ['psp reference', 'merchant reference', 'settlement date', 'batch number']
    if any(indicator in headers_str for indicator in adyen_indicators):
        return "adyen"
    
    return None


def _detect_stripe_report_type(headers: list, headers_str: str) -> Optional[str]:
    """Detect specific Stripe report type."""
    # Balance transactions
    if 'balance_transaction_id' in headers_str or ('type' in headers and 'amount' in headers and 'fee' in headers):
        return "balance_transactions"
    
    # Charges
    if 'charge_id' in headers_str and 'amount_refunded' in headers_str:
        return "charges"
    
    # Payouts
    if 'payout_id' in headers_str or 'arrival_date' in headers_str:
        return "payouts"
    
    # Refunds
    if 'refund_id' in headers_str and 'charge_id' in headers_str:
        return "refunds"
    
    # Disputes
    if 'dispute_id' in headers_str and 'status' in headers_str and 'reason' in headers_str:
        return "disputes"
    
    # Fees
    if 'fee_id' in headers_str or ('fee_type' in headers_str and 'fee' in headers_str):
        return "fees"
    
    # Default to balance_transactions for generic Stripe files
    if 'date' in headers and 'amount' in headers:
        return "balance_transactions"
    
    return None


def _detect_adyen_report_type(headers: list, headers_str: str) -> Optional[str]:
    """Detect specific Adyen report type."""
    # Settlement Details
    if 'psp reference' in headers_str and 'type' in headers_str and ('net credit' in headers_str or 'net debit' in headers_str):
        return "settlement_details"
    
    # Payment Accounting
    if 'payable (sc)' in headers_str or ('commission (sc)' in headers_str and 'booking date' in headers_str):
        return "payment_accounting"
    
    # Modifications
    if 'modification reference' in headers_str and ('gross debit' in headers_str or 'gross credit' in headers_str):
        return "modifications"
    
    # Disputes
    if 'chargeback' in headers_str or 'secondchargeback' in headers_str or 'reversed' in headers_str:
        return "disputes"
    
    # Merchant Payout
    if 'payout date' in headers_str and ('invoice deduction' in headers_str or 'reserve' in headers_str):
        return "merchant_payout"
    
    # Aggregated Settlement
    if 'num txs' in headers_str or ('bank/card commission' in headers_str):
        return "aggregated_settlement"
    
    # Default to settlement_details for generic Adyen files
    if 'psp reference' in headers_str:
        return "settlement_details"
    
    return None

