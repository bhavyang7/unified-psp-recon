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

  const loadData = async () => {
    setLoading(true);
    try {
      const [reconData, statsData] = await Promise.all([
        getReconciliation(),
        getStats(),
      ]);
      setReconciliation(reconData);
      setStats(statsData);
    } catch (error) {
      console.error('Error loading data:', error);
      alert('Error loading data. Make sure the backend is running.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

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

        {loading && <div className="loading">Loading...</div>}

        {stats && (
          <div className="stats-grid">
            <div className="stat-card">
              <h3>PSPs</h3>
              <p className="stat-value">{stats.psp_count}</p>
            </div>
            <div className="stat-card">
              <h3>Total Transactions</h3>
              <p className="stat-value">{stats.total_transactions.toLocaleString()}</p>
            </div>
            <div className="stat-card">
              <h3>Total Amount</h3>
              <p className="stat-value">${stats.total_amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
            </div>
            <div className="stat-card">
              <h3>Date Range</h3>
              <p className="stat-value">
                {stats.earliest_date && stats.latest_date
                  ? `${stats.earliest_date} to ${stats.latest_date}`
                  : 'N/A'}
              </p>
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
        </div>

        {activeTab === 'overview' && reconciliation && (
          <div className="tab-content">
            <h2>PSP Totals</h2>
            <TableView
              data={reconciliation.totals}
              columns={['psp', 'count', 'total', 'currency']}
            />
            <h2>Unmatched Transactions</h2>
            <TableView
              data={reconciliation.unmatched}
              columns={['psp', 'count', 'total']}
            />
          </div>
        )}

        {activeTab === 'mismatches' && reconciliation && (
          <div className="tab-content">
            <h2>Reconciliation Mismatches</h2>
            {reconciliation.mismatches.length === 0 ? (
              <p>No mismatches found. All transactions are reconciled!</p>
            ) : (
              <TableView
                data={reconciliation.mismatches}
                columns={['psp1', 'psp2', 'date', 'amount1', 'amount2', 'difference', 'reference']}
              />
            )}
          </div>
        )}

        {activeTab === 'ledger' && (
          <div className="tab-content">
            <h2>Transaction Ledger</h2>
            <TableView
              data={[]}
              columns={['id', 'psp', 'date', 'amount', 'currency', 'description', 'reference', 'type']}
              loadData={async () => {
                const { getLedger } = await import('../lib/api');
                return getLedger(1000, 0);
              }}
            />
          </div>
        )}
      </main>
    </>
  );
}

