"""
FastAPI main application for unified PSP reconciliation.
"""
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
import duckdb
from pathlib import Path
import json
import zipfile
import io
from typing import List

from app.db import get_db, init_schema
from app.reconciliation import reconcile_transactions, export_all_tables
from app.parsers.stripe import parse_stripe_file
from app.parsers.adyen import parse_adyen_file

app = FastAPI(title="Unified PSP Reconciliation API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize schema on startup
@app.on_event("startup")
async def startup():
    conn = get_db()
    init_schema(conn)


@app.get("/")
async def root():
    return {"message": "Unified PSP Reconciliation API"}


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload and parse a PSP file (Stripe or Adyen CSV)."""
    conn = get_db()
    
    try:
        contents = await file.read()
        filename = file.filename.lower()
        
        # Determine parser based on filename
        if "stripe" in filename or "balance_change" in filename or "payout" in filename:
            result = parse_stripe_file(conn, contents, filename)
        elif "adyen" in filename or "settlement" in filename:
            result = parse_adyen_file(conn, contents, filename)
        else:
            raise HTTPException(
                status_code=400,
                detail="Unknown file type. Expected Stripe or Adyen CSV."
            )
        
        return {
            "success": True,
            "filename": file.filename,
            "records_imported": result.get("count", 0),
            "message": result.get("message", "File processed successfully")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/reconciliation")
async def get_reconciliation():
    """Get reconciliation summary and mismatches."""
    conn = get_db()
    try:
        summary = reconcile_transactions(conn)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/ledger")
async def get_ledger(limit: int = 1000, offset: int = 0):
    """Get transactions ledger."""
    conn = get_db()
    try:
        query_result = conn.execute("""
            SELECT * FROM transactions
            ORDER BY date DESC
            LIMIT ? OFFSET ?
        """, [limit, offset])
        
        columns = [desc[0] for desc in query_result.description]
        rows = query_result.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/export")
async def export_all():
    """Export all tables as a ZIP file."""
    conn = get_db()
    try:
        data = export_all_tables(conn)
        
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
    """Get overall statistics."""
    conn = get_db()
    try:
        stats = conn.execute("""
            SELECT 
                COUNT(DISTINCT psp) as psp_count,
                COUNT(*) as total_transactions,
                SUM(amount) as total_amount,
                MIN(date) as earliest_date,
                MAX(date) as latest_date
            FROM transactions
        """).fetchone()
        
        return {
            "psp_count": stats[0],
            "total_transactions": stats[1],
            "total_amount": float(stats[2]) if stats[2] else 0,
            "earliest_date": str(stats[3]) if stats[3] else None,
            "latest_date": str(stats[4]) if stats[4] else None
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

