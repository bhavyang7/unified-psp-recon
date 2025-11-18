"""
Router to dispatch CSV files to appropriate parsers based on detection.
"""
import duckdb
from typing import Dict
from .detect import detect_report_type
from .stripe import (
    parse_balance_transactions,
    parse_charges,
    parse_payouts,
    parse_refunds,
    parse_disputes,
    parse_fees
)


# Stripe parsers mapping
STRIPE_PARSERS = {
    "balance_transactions": parse_balance_transactions,
    "charges": parse_charges,
    "payouts": parse_payouts,
    "refunds": parse_refunds,
    "disputes": parse_disputes,
    "fees": parse_fees,
}

# Adyen parsers mapping
from .adyen import (
    parse_settlement_details,
    parse_payment_accounting,
    parse_modifications,
    parse_disputes,
    parse_merchant_payout,
    parse_aggregated_settlement
)

ADYEN_PARSERS = {
    "settlement_details": parse_settlement_details,
    "payment_accounting": parse_payment_accounting,
    "modifications": parse_modifications,
    "disputes": parse_disputes,
    "merchant_payout": parse_merchant_payout,
    "aggregated_settlement": parse_aggregated_settlement,
}


def parse_file(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict:
    """
    Parse a CSV file by detecting its type and routing to appropriate parser.
    
    Returns:
        Dict with 'count', 'raw_count', 'message'
    """
    # Detect report type
    detection = detect_report_type(contents, filename)
    provider = detection["provider"]
    report_type = detection["report_type"]
    
    # Route to appropriate parser
    if provider == "stripe":
        parser = STRIPE_PARSERS.get(report_type)
        if parser:
            return parser(conn, contents, filename)
        else:
            # Fallback to balance_transactions parser
            return parse_balance_transactions(conn, contents, filename)
    
    elif provider == "adyen":
        parser = ADYEN_PARSERS.get(report_type)
        if parser:
            return parser(conn, contents, filename)
        else:
            # Fallback to settlement_details parser
            return parse_settlement_details(conn, contents, filename)
    
    else:
        raise ValueError(f"Unknown provider: {provider}")

