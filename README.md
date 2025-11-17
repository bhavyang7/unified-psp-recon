# Unified PSP Reconciliation

A full-stack application for reconciling transactions across multiple Payment Service Providers (PSPs) like Stripe and Adyen.

## Features

- 📊 **Unified Transaction Ledger**: Normalize transactions from multiple PSPs into a single database
- 🔍 **Reconciliation Engine**: Automatically match and identify discrepancies between PSPs
- 📁 **CSV Import**: Upload Stripe and Adyen CSV files via drag-and-drop interface
- 📈 **Analytics Dashboard**: View totals, mismatches, and unmatched transactions
- 💾 **Data Export**: Export all tables as JSON files in a ZIP archive

## Tech Stack

### Backend
- **FastAPI**: Modern Python web framework
- **DuckDB**: In-process analytical database
- **Python 3.13+**: Runtime environment

### Frontend
- **Next.js 14**: React framework
- **TypeScript**: Type-safe JavaScript
- **Axios**: HTTP client

## Project Structure

```
unified-psp-recon/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── db.py              # Database setup and schema
│   │   ├── main.py            # FastAPI application
│   │   ├── reconciliation.py # Reconciliation logic
│   │   └── parsers/
│   │       ├── stripe.py      # Stripe CSV parser
│   │       └── adyen.py       # Adyen CSV parser
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── pages/
    │   │   ├── index.tsx      # Main dashboard
    │   │   └── _app.tsx
    │   ├── components/
    │   │   ├── FileUploader.tsx
    │   │   └── TableView.tsx
    │   ├── lib/
    │   │   └── api.ts         # API client
    │   └── styles/
    │       └── globals.css
    ├── package.json
    └── tsconfig.json
```

## Installation

### Backend Setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Frontend Setup

```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_BASE=http://localhost:8000" > .env.local
```

## Running the Application

### Start Backend Server

```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

### Start Frontend Server

```bash
cd frontend
npm run dev
```

The UI will be available at `http://localhost:3000`

## Usage

1. **Upload CSV Files**: Drag and drop or browse for CSV files from:
   - Stripe: `balance_change_from_activity.itemized.*` or `payouts.itemized.*`
   - Adyen: Settlement detail report CSVs

2. **View Reconciliation**: 
   - **Overview**: See totals per PSP and unmatched transactions
   - **Mismatches**: Review discrepancies between PSPs
   - **Ledger**: Browse all transactions

3. **Export Data**: Click "Export All" to download all tables as JSON files in a ZIP archive

## API Endpoints

- `POST /api/upload` - Upload and parse CSV files
- `GET /api/reconciliation` - Get reconciliation summary
- `GET /api/ledger` - Get transaction ledger (with pagination)
- `GET /api/stats` - Get overall statistics
- `GET /api/export` - Export all tables as ZIP

## Database Schema

The application uses DuckDB with the following unified tables:

- **transactions**: All transactions from all PSPs
- **fees**: Fee entries extracted from transactions
- **payouts**: Payout/settlement entries
- **reconciliation_mismatches**: View showing unmatched or mismatched transactions

## Extending the Project

To add support for additional PSPs:

1. Create a new parser in `backend/app/parsers/` (see `stripe.py` or `adyen.py` for examples)
2. Add the parser import and routing logic in `backend/app/main.py`
3. Ensure the parser normalizes data to the unified schema

## License

MIT

