import { useState, useEffect } from 'react';
import Head from 'next/head';
import FileUploader from '../components/FileUploader';
import TableView from '../components/TableView';
import { getReconciliation, getStats, exportAll, ReconciliationSummary, Stats } from '../lib/api';

export default function Home() {
  const [reconciliation, setReconciliation] = useState<ReconciliationSummary | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'mismatches' | 'ledger'>('overview');
  const [selectedProvider, setSelectedProvider] = useState<string>('unified');

  const loadData = async () => {
    setLoading(true);
    try {
      const provider = selectedProvider === 'unified' ? undefined : selectedProvider;
      const [reconData, statsData] = await Promise.all([
        getReconciliation(provider),
        getStats(),
      ]);
      setReconciliation(reconData);
      setStats(statsData);
    } catch (error: any) {
      console.error('Error loading data:', error);
      const errorMessage = error.response?.data?.detail || error.message || 'Unknown error';
      console.error('Full error:', error);
      alert(`Error loading data: ${errorMessage}. Make sure the backend is running at http://localhost:8000`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedProvider]);

  const handleFileUploaded = () => {
    loadData();
  };

  const handleExport = async () => {
    try {
      const blob = await exportAll();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'reconciliation_export.zip';
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error('Error exporting:', error);
      alert('Error exporting data');
    }
  };

  return (
    <>
      <Head>
        <title>Unified PSP Reconciliation</title>
        <meta name="description" content="Reconcile transactions across payment service providers" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="icon" href="/favicon.ico" />
      </Head>

      <main className="container">
        <header className="header">
          <h1>Unified PSP Reconciliation</h1>
          <p>Upload Stripe and Adyen CSV files to reconcile transactions</p>
        </header>

        <FileUploader onUploaded={handleFileUploaded} />

        {loading && <div className="loading">Loading data...</div>}

        {!loading && !stats && !reconciliation && (
          <div className="empty-state">
            <p>No data loaded. Upload CSV files to get started.</p>
          </div>
        )}

        {stats && (
          <div className="stats-section">
            <div className="provider-selector" style={{ marginBottom: '20px' }}>
              <label>Provider: </label>
              <select 
                value={selectedProvider} 
                onChange={(e) => setSelectedProvider(e.target.value)}
                style={{ padding: '8px', fontSize: '14px', marginLeft: '10px' }}
              >
                <option value="unified">Unified (All)</option>
                <option value="stripe">Stripe</option>
                <option value="adyen">Adyen</option>
              </select>
            </div>
            
            <div className="stats-grid">
              <div className="stat-card">
                <h3>Stripe Events</h3>
                <p className="stat-value">{stats.stripe.total_events.toLocaleString()}</p>
                <p className="stat-label">Net: ${stats.stripe.total_net.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
              </div>
              <div className="stat-card">
                <h3>Adyen Events</h3>
                <p className="stat-value">{stats.adyen.total_events.toLocaleString()}</p>
                <p className="stat-label">Net: ${stats.adyen.total_net.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
              </div>
              <div className="stat-card">
                <h3>Total Gross</h3>
                <p className="stat-value">${(stats.stripe.total_gross + stats.adyen.total_gross).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
              </div>
              <div className="stat-card">
                <h3>Total Fees</h3>
                <p className="stat-value">${(stats.stripe.total_fees + stats.adyen.total_fees).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
              </div>
            </div>
          </div>
        )}

        <div className="tabs">
          <button
            className={activeTab === 'overview' ? 'active' : ''}
            onClick={() => setActiveTab('overview')}
          >
            Overview
          </button>
          <button
            className={activeTab === 'mismatches' ? 'active' : ''}
            onClick={() => setActiveTab('mismatches')}
          >
            Mismatches
          </button>
          <button
            className={activeTab === 'ledger' ? 'active' : ''}
            onClick={() => setActiveTab('ledger')}
          >
            Ledger
          </button>
          <button className="export-btn" onClick={handleExport}>
            Export All
          </button>
          <a href="/analytics" style={{ marginLeft: '10px', padding: '8px 16px', textDecoration: 'none', backgroundColor: '#4CAF50', color: 'white', borderRadius: '4px' }}>
            📊 Analytics
          </a>
        </div>

        {activeTab === 'overview' && reconciliation && (
          <div className="tab-content">
            <h2>Reconciliation Summary</h2>
            {reconciliation.providers ? (
              <>
                <p><strong>Total Providers:</strong> {reconciliation.total_providers}</p>
                <TableView
                  data={reconciliation.providers}
                  columns={['provider', 'total_events', 'total_gross', 'total_fees', 'total_net']}
                />
              </>
            ) : (
              <>
                <div style={{ marginBottom: '20px' }}>
                  <p><strong>Total Events:</strong> {reconciliation.total_events || 0}</p>
                  <p><strong>Total Gross:</strong> ${(reconciliation.total_gross || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
                  <p><strong>Total Fees:</strong> ${(reconciliation.total_fees || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
                  <p><strong>Total Net:</strong> ${(reconciliation.total_net || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
                </div>
                {reconciliation.missing_payouts_count !== undefined && reconciliation.missing_payouts_count > 0 && (
                  <div style={{ marginBottom: '20px' }}>
                    <h3>Missing Payouts: {reconciliation.missing_payouts_count}</h3>
                    {reconciliation.missing_payouts && reconciliation.missing_payouts.length > 0 && (
                      <TableView
                        data={reconciliation.missing_payouts}
                        columns={['reference', 'date', 'amount', 'currency']}
                      />
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {activeTab === 'mismatches' && reconciliation && (
          <div className="tab-content">
            <h2>Reconciliation Exceptions</h2>
            {reconciliation.amount_mismatches_count === 0 && reconciliation.missing_payouts_count === 0 ? (
              <p>No exceptions found. All transactions are reconciled!</p>
            ) : (
              <>
                {reconciliation.amount_mismatches && reconciliation.amount_mismatches.length > 0 && (
                  <div style={{ marginBottom: '30px' }}>
                    <h3>Amount Mismatches ({reconciliation.amount_mismatches_count})</h3>
                    <TableView
                      data={reconciliation.amount_mismatches}
                      columns={['reference', 'date', 'gross', 'fee', 'net', 'difference']}
                    />
                  </div>
                )}
                {reconciliation.missing_payouts && reconciliation.missing_payouts.length > 0 && (
                  <div>
                    <h3>Missing Payouts ({reconciliation.missing_payouts_count})</h3>
                    <TableView
                      data={reconciliation.missing_payouts}
                      columns={['reference', 'date', 'amount', 'currency']}
                    />
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {activeTab === 'ledger' && (
          <div className="tab-content">
            <h2>Events Ledger</h2>
            <TableView
              data={[]}
              columns={['provider', 'provider_event_type', 'psp_reference', 'event_datetime', 'gross_amount', 'fee_amount', 'net_amount', 'currency', 'direction']}
              loadData={async () => {
                const { getLedger } = await import('../lib/api');
                const provider = selectedProvider === 'unified' ? undefined : selectedProvider;
                return getLedger(provider, 1000, 0);
              }}
            />
          </div>
        )}
      </main>
    </>
  );
}

