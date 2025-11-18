"""
FastAPI main application for Multi-PSP reconciliation.
New MVP architecture with raw tables and normalized events.
"""
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
import duckdb
from pathlib import Path
import json
import zipfile
import io
import csv
from typing import List, Optional, Dict, Any

from app.db import get_db, init_schema
from app.parsers.parser_router import parse_file
from app.reconciliation.engine import reconcile_stripe, reconcile_adyen, reconcile_unified
from app.routers import analytics

app = FastAPI(title="Unified PSP Reconciliation API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(analytics.router)

# Initialize schema on startup
@app.on_event("startup")
async def startup():
    conn = get_db()
    init_schema(conn)
    print("✅ Database schema initialized")


@app.get("/")
async def root():
    return {"message": "Unified PSP Reconciliation API"}


def process_single_file(conn: duckdb.DuckDBPyConnection, contents: bytes, filename: str) -> Dict[str, Any]:
    """Process a single file using new parser router."""
    try:
        print(f"Processing file: {filename} ({len(contents)} bytes)")
        result = parse_file(conn, contents, filename)
        return {
            "filename": filename,
            "records_imported": result.get("count", 0),
            "raw_count": result.get("raw_count", 0),
            "message": result.get("message", "File processed successfully")
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error processing file: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")



@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload and parse a single PSP file (Stripe or Adyen CSV)."""
    conn = get_db()
    
    try:
        contents = await file.read()
        filename = file.filename or "unknown.csv"
        result = process_single_file(conn, contents, filename)
        
        return {
            "success": True,
            **result
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Exception during upload: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/upload-multiple")
async def upload_multiple_files(files: List[UploadFile] = File(...)):
    """Upload and parse multiple PSP files (Stripe or Adyen CSV)."""
    conn = get_db()
    
    results = []
    errors = []
    
    for file in files:
        try:
            contents = await file.read()
            filename = file.filename or "unknown.csv"
            result = process_single_file(conn, contents, filename)
            results.append({
                "success": True,
                **result
            })
        except HTTPException as e:
            errors.append({
                "filename": file.filename or "unknown.csv",
                "error": e.detail
            })
        except Exception as e:
            print(f"Exception processing {file.filename}: {e}")
            import traceback
            traceback.print_exc()
            errors.append({
                "filename": file.filename or "unknown.csv",
                "error": str(e)
            })
    
    total_records = sum(r.get("records_imported", 0) for r in results)
    
    return {
        "success": len(errors) == 0,
        "files_processed": len(results),
        "files_failed": len(errors),
        "total_records_imported": total_records,
        "results": results,
        "errors": errors,
        "message": f"Processed {len(results)} file(s) successfully, {len(errors)} failed. Total records: {total_records}"
    }


@app.get("/api/reconciliation")
async def get_reconciliation(provider: Optional[str] = None):
    """Get reconciliation summary. Optionally filter by provider (stripe/adyen/unified)."""
    conn = get_db()
    try:
        if provider == "stripe":
            return reconcile_stripe(conn)
        elif provider == "adyen":
            return reconcile_adyen(conn)
        else:
            return reconcile_unified(conn)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/ledger")
async def get_ledger(provider: Optional[str] = None, limit: int = 1000, offset: int = 0):
    """Get events ledger. Optionally filter by provider."""
    conn = get_db()
    try:
        if provider == "stripe":
            query_result = conn.execute("""
                SELECT 
                    *,
                    CASE 
                        WHEN payout_id IS NOT NULL THEN 'reconciled'
                        WHEN direction = 'inflow' AND net_amount > 0 THEN 'unreconciled'
                        ELSE 'n/a'
                    END as reconciliation_status
                FROM stripe_events
                ORDER BY event_datetime DESC
                LIMIT ? OFFSET ?
            """, [limit, offset])
        elif provider == "adyen":
            query_result = conn.execute("""
                SELECT 
                    *,
                    CASE 
                        WHEN payout_id IS NOT NULL THEN 'reconciled'
                        WHEN direction = 'inflow' AND net_amount > 0 THEN 'unreconciled'
                        ELSE 'n/a'
                    END as reconciliation_status
                FROM adyen_events
                ORDER BY event_datetime DESC
                LIMIT ? OFFSET ?
            """, [limit, offset])
        else:
            # Unified view
            query_result = conn.execute("""
                SELECT 
                    *,
                    CASE 
                        WHEN payout_id IS NOT NULL THEN 'reconciled'
                        WHEN direction = 'inflow' AND net_amount > 0 THEN 'unreconciled'
                        ELSE 'n/a'
                    END as reconciliation_status
                FROM (
                    SELECT *, 'stripe' as source FROM stripe_events
                    UNION ALL
                    SELECT *, 'adyen' as source FROM adyen_events
                )
                ORDER BY event_datetime DESC
                LIMIT ? OFFSET ?
            """, [limit, offset])
        
        columns = [desc[0] for desc in query_result.description]
        rows = query_result.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/export")
async def export_all():
    """Export normalized events as a ZIP file."""
    conn = get_db()
    try:
        # Export normalized events
        stripe_events = conn.execute("SELECT * FROM stripe_events").fetchall()
        adyen_events = conn.execute("SELECT * FROM adyen_events").fetchall()
        
        # Get column names
        stripe_cols = [desc[0] for desc in conn.execute("SELECT * FROM stripe_events LIMIT 1").description]
        adyen_cols = [desc[0] for desc in conn.execute("SELECT * FROM adyen_events LIMIT 1").description]
        
        data = {
            "stripe_events": [dict(zip(stripe_cols, row)) for row in stripe_events],
            "adyen_events": [dict(zip(adyen_cols, row)) for row in adyen_events]
        }
        
        # Create ZIP in memory
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for table_name, rows in data.items():
                json_str = json.dumps(rows, indent=2, default=str)
                zip_file.writestr(f"{table_name}.json", json_str)
        
        zip_buffer.seek(0)
        
        return FileResponse(
            zip_buffer,
            media_type="application/zip",
            filename="reconciliation_export.zip"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/stats")
async def get_stats():
    """Get overall statistics from normalized events."""
    conn = get_db()
    try:
        # Get stats from both providers
        stripe_stats = conn.execute("""
            SELECT 
                COUNT(*) as total_events,
                SUM(gross_amount) as total_gross,
                SUM(fee_amount) as total_fees,
                SUM(net_amount) as total_net,
                MIN(event_datetime) as earliest_date,
                MAX(event_datetime) as latest_date,
                COUNT(DISTINCT currency) as currencies
            FROM stripe_events
        """).fetchone()
        
        adyen_stats = conn.execute("""
            SELECT 
                COUNT(*) as total_events,
                SUM(gross_amount) as total_gross,
                SUM(fee_amount) as total_fees,
                SUM(net_amount) as total_net,
                MIN(event_datetime) as earliest_date,
                MAX(event_datetime) as latest_date,
                COUNT(DISTINCT currency) as currencies
            FROM adyen_events
        """).fetchone()
        
        return {
            "stripe": {
                "total_events": stripe_stats[0] or 0,
                "total_gross": float(stripe_stats[1] or 0),
                "total_fees": float(stripe_stats[2] or 0),
                "total_net": float(stripe_stats[3] or 0),
                "earliest_date": str(stripe_stats[4]) if stripe_stats[4] else None,
                "latest_date": str(stripe_stats[5]) if stripe_stats[5] else None,
                "currencies": stripe_stats[6] or 0
            },
            "adyen": {
                "total_events": adyen_stats[0] or 0,
                "total_gross": float(adyen_stats[1] or 0),
                "total_fees": float(adyen_stats[2] or 0),
                "total_net": float(adyen_stats[3] or 0),
                "earliest_date": str(adyen_stats[4]) if adyen_stats[4] else None,
                "latest_date": str(adyen_stats[5]) if adyen_stats[5] else None,
                "currencies": adyen_stats[6] or 0
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

