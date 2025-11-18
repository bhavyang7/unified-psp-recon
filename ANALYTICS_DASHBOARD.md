# 📊 Advanced Analytics Dashboard

## Overview

The Advanced Analytics Dashboard provides comprehensive insights into your PSP reconciliation data with interactive charts and visualizations.

## Features

### 1. **Overview Metrics**
- Total Events count
- Total Gross Revenue
- Total Fees
- Total Net Revenue
- Currency breakdown
- Active days tracking

### 2. **Time Series Analysis**
- **Revenue Over Time**: Area chart showing gross revenue, net revenue, and fees over time
- **Granularity Options**: Daily, Weekly, or Monthly views
- **Date Range**: Configurable start and end dates (defaults to last 30 days for daily view)

### 3. **Event Types Breakdown**
- Bar chart showing distribution of event types
- Metrics: Gross, Net, and Fees per event type
- Helps identify which transaction types drive the most revenue

### 4. **Payment Methods Analysis**
- **Bar Chart**: Top payment methods by net revenue
- **Pie Chart**: Payment method distribution
- **Fee Rate Analysis**: Average fee rates per payment method
- Helps optimize payment method mix

### 5. **Fees Analysis**
- Detailed fee breakdown by event type
- Total fees, average fees, min/max fees
- Fee rate percentage
- Identifies high-fee transaction types

### 6. **Disputes & Chargebacks**
- Dispute rate calculation
- Total dispute amount
- Breakdown by dispute type (dispute, chargeback, secondchargeback, reversed)
- Bar chart showing dispute counts and amounts
- Critical for risk management

### 7. **Payouts Timeline**
- Line chart showing payout amounts and counts over time
- Helps track payout frequency and amounts
- Identifies payout patterns

### 8. **Reconciliation Exceptions**
- Summary of reconciliation exceptions by type
- Separate views for Stripe and Adyen
- Bar charts showing exception counts
- Helps identify data quality issues

### 9. **Currency Breakdown**
- Pie chart showing revenue distribution by currency
- Helps understand multi-currency operations

## API Endpoints

All endpoints are under `/api/analytics/`:

1. **GET `/api/analytics/overview`**
   - Returns high-level overview metrics
   - Query params: `provider` (optional: stripe, adyen, or unified)

2. **GET `/api/analytics/time-series`**
   - Returns time series data for revenue trends
   - Query params: `provider`, `granularity` (day/week/month), `start_date`, `end_date`

3. **GET `/api/analytics/payment-methods`**
   - Returns payment method analytics
   - Query params: `provider`

4. **GET `/api/analytics/fees-analysis`**
   - Returns detailed fee analysis
   - Query params: `provider`

5. **GET `/api/analytics/disputes-chargebacks`**
   - Returns disputes and chargebacks analysis
   - Query params: `provider`

6. **GET `/api/analytics/payouts-analysis`**
   - Returns payouts timeline data
   - Query params: `provider`

7. **GET `/api/analytics/exceptions-summary`**
   - Returns reconciliation exceptions summary
   - Query params: `provider`

## Frontend Components

### Analytics Page (`/analytics`)
- Full-featured dashboard with all visualizations
- Provider filter (Unified, Stripe, Adyen)
- Time granularity selector (Daily, Weekly, Monthly)
- Responsive design with Recharts library

### Navigation
- Accessible from main page via "📊 Analytics" button
- Direct URL: `http://localhost:3000/analytics`

## Technologies Used

- **Backend**: FastAPI with DuckDB queries
- **Frontend**: Next.js with Recharts for visualizations
- **Charts**: Area charts, Bar charts, Line charts, Pie charts
- **Styling**: Tailwind CSS (via inline styles and global CSS)

## Data Sources

The analytics dashboard queries from:
- `stripe_events` table (normalized Stripe events)
- `adyen_events` table (normalized Adyen events)
- `reconciliation_exceptions_stripe` table
- `reconciliation_exceptions_adyen` table

## Usage

1. **Access the Dashboard**:
   - Navigate to `http://localhost:3000/analytics`
   - Or click "📊 Analytics" button from the main page

2. **Filter by Provider**:
   - Select "Unified" to see combined data
   - Select "Stripe" or "Adyen" for provider-specific analytics

3. **Change Time Period**:
   - Select Daily, Weekly, or Monthly granularity
   - Data automatically refreshes

4. **View Charts**:
   - Scroll through different analytics sections
   - Hover over chart elements for detailed tooltips
   - All amounts are formatted as currency

## Performance

- All queries are optimized with indexes on key columns
- Data is aggregated at the database level for fast rendering
- Charts use responsive containers for optimal display

## Future Enhancements

Potential additions:
- Export charts as images/PDFs
- Custom date range picker
- Drill-down capabilities
- Real-time data updates
- Comparison mode (compare periods)
- Alert thresholds for anomalies

