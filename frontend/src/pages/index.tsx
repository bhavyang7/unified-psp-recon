import { useState, useEffect } from 'react';
import Head from 'next/head';
import FileUploader from '../components/FileUploader';
import TableView from '../components/TableView';
import { getReconciliation, getStats, exportAll, ReconciliationSummary, Stats } from '../lib/api';

export default function Home() {
  const [reconciliation, setReconciliation] = useState<ReconciliationSummary | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [stripeReconciliation, setStripeReconciliation] = useState<ReconciliationSummary | null>(null);
  const [adyenReconciliation, setAdyenReconciliation] = useState<ReconciliationSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'mismatches' | 'ledger'>('overview');
  const [selectedProvider, setSelectedProvider] = useState<string>('unified');

  const loadData = async () => {
    setLoading(true);
    try {
      const provider = selectedProvider === 'unified' ? undefined : selectedProvider;
      const promises: Promise<any>[] = [
        getReconciliation(provider),
        getStats(),
      ];
      
      // If unified view, also load individual provider reconciliations
      if (selectedProvider === 'unified') {
        promises.push(getReconciliation('stripe'));
        promises.push(getReconciliation('adyen'));
      }
      
      const results = await Promise.all(promises);
      setReconciliation(results[0]);
      setStats(results[1]);
      
      if (selectedProvider === 'unified') {
        setStripeReconciliation(results[2]);
        setAdyenReconciliation(results[3]);
      } else {
        setStripeReconciliation(null);
        setAdyenReconciliation(null);
      }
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
                {/* Unified View - Show provider breakdown with reconciliation info */}
                <div style={{ 
                  marginBottom: '20px', 
                  padding: '15px', 
                  backgroundColor: '#e7f3ff',
                  border: '2px solid #0070f3',
                  borderRadius: '8px'
                }}>
                  <h3 style={{ marginTop: 0 }}>📊 Multi-Provider Reconciliation Summary</h3>
                  <p><strong>Total Providers:</strong> {reconciliation.total_providers}</p>
                </div>
                
                {/* Show reconciliation status for each provider */}
                {stripeReconciliation && (
                  <div style={{ 
                    marginBottom: '20px', 
                    padding: '15px', 
                    backgroundColor: stripeReconciliation.missing_payouts_count === 0 ? '#d4edda' : '#fff3cd',
                    border: `2px solid ${stripeReconciliation.missing_payouts_count === 0 ? '#28a745' : '#ffc107'}`,
                    borderRadius: '8px'
                  }}>
                    <h3 style={{ marginTop: 0, marginBottom: '10px' }}>💳 Stripe Reconciliation Status</h3>
                    <p style={{ fontSize: '16px', marginBottom: '10px' }}>
                      <strong>Status:</strong>{' '}
                      <span style={{
                        color: stripeReconciliation.missing_payouts_count === 0 ? '#28a745' : '#dc3545',
                        fontWeight: 'bold'
                      }}>
                        {stripeReconciliation.missing_payouts_count === 0 
                          ? '✅ All Reconciled' 
                          : `⚠️ ${stripeReconciliation.missing_payouts_count || 0} Unreconciled Transactions`}
                      </span>
                    </p>
                    {stripeReconciliation.payout_linking && (
                      <div style={{ marginTop: '10px', padding: '10px', backgroundColor: 'white', borderRadius: '4px' }}>
                        <p style={{ marginBottom: '8px', fontWeight: 'bold' }}>Payout Linking Results:</p>
                        <div style={{ display: 'flex', gap: '20px', flexWrap: 'wrap' }}>
                          <span style={{ color: '#28a745' }}>
                            ✅ Linked: <strong>{stripeReconciliation.payout_linking.linked_count || 0}</strong> transactions
                          </span>
                          <span style={{ color: '#dc3545' }}>
                            ⚠️ Unmatched Payouts: <strong>{stripeReconciliation.payout_linking.unmatched_payouts_count || 0}</strong>
                          </span>
                          <span style={{ color: '#dc3545' }}>
                            ⚠️ Unmatched Transactions: <strong>{stripeReconciliation.payout_linking.unmatched_transactions_count || 0}</strong>
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                )}
                
                {adyenReconciliation && (
                  <div style={{ 
                    marginBottom: '20px', 
                    padding: '15px', 
                    backgroundColor: adyenReconciliation.missing_payouts_count === 0 ? '#d4edda' : '#fff3cd',
                    border: `2px solid ${adyenReconciliation.missing_payouts_count === 0 ? '#28a745' : '#ffc107'}`,
                    borderRadius: '8px'
                  }}>
                    <h3 style={{ marginTop: 0, marginBottom: '10px' }}>🌍 Adyen Reconciliation Status</h3>
                    <p style={{ fontSize: '16px', marginBottom: '10px' }}>
                      <strong>Status:</strong>{' '}
                      <span style={{
                        color: adyenReconciliation.missing_payouts_count === 0 ? '#28a745' : '#dc3545',
                        fontWeight: 'bold'
                      }}>
                        {adyenReconciliation.missing_payouts_count === 0 
                          ? '✅ All Reconciled' 
                          : `⚠️ ${adyenReconciliation.missing_payouts_count || 0} Unreconciled Transactions`}
                      </span>
                    </p>
                    {adyenReconciliation.payout_linking && (
                      <div style={{ marginTop: '10px', padding: '10px', backgroundColor: 'white', borderRadius: '4px' }}>
                        <p style={{ marginBottom: '8px', fontWeight: 'bold' }}>Payout Linking Results:</p>
                        <div style={{ display: 'flex', gap: '20px', flexWrap: 'wrap' }}>
                          <span style={{ color: '#28a745' }}>
                            ✅ Linked: <strong>{adyenReconciliation.payout_linking.linked_count || 0}</strong> transactions
                          </span>
                          <span style={{ color: '#dc3545' }}>
                            ⚠️ Unmatched Payouts: <strong>{adyenReconciliation.payout_linking.unmatched_payouts_count || 0}</strong>
                          </span>
                          <span style={{ color: '#dc3545' }}>
                            ⚠️ Unmatched Batches: <strong>{adyenReconciliation.payout_linking.unmatched_batches_count || 0}</strong>
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                )}
                
                <TableView
                  data={reconciliation.providers}
                  columns={['provider', 'total_events', 'total_gross', 'total_fees', 'total_net']}
                />
              </>
            ) : (
              <>
                {/* Reconciliation Status Banner */}
                <div style={{ 
                  marginBottom: '20px', 
                  padding: '15px', 
                  backgroundColor: reconciliation.missing_payouts_count === 0 ? '#d4edda' : '#fff3cd',
                  border: `2px solid ${reconciliation.missing_payouts_count === 0 ? '#28a745' : '#ffc107'}`,
                  borderRadius: '8px'
                }}>
                  <h3 style={{ marginTop: 0, marginBottom: '10px' }}>📊 Reconciliation Status</h3>
                  <p style={{ fontSize: '18px', marginBottom: '10px' }}>
                    <strong>Status:</strong>{' '}
                    <span style={{
                      color: reconciliation.missing_payouts_count === 0 ? '#28a745' : '#dc3545',
                      fontWeight: 'bold',
                      fontSize: '20px'
                    }}>
                      {reconciliation.missing_payouts_count === 0 
                        ? '✅ All Reconciled' 
                        : `⚠️ ${reconciliation.missing_payouts_count || 0} Unreconciled Transactions`}
                    </span>
                  </p>
                  {reconciliation.payout_linking && (
                    <div style={{ marginTop: '10px', padding: '10px', backgroundColor: 'white', borderRadius: '4px' }}>
                      <p style={{ marginBottom: '8px', fontWeight: 'bold' }}>Payout Linking Results:</p>
                      <div style={{ display: 'flex', gap: '20px', flexWrap: 'wrap' }}>
                        <span style={{ color: '#28a745' }}>
                          ✅ Linked: <strong>{reconciliation.payout_linking.linked_count || 0}</strong> transactions
                        </span>
                        <span style={{ color: '#dc3545' }}>
                          ⚠️ Unmatched Payouts: <strong>{reconciliation.payout_linking.unmatched_payouts_count || 0}</strong>
                        </span>
                        <span style={{ color: '#dc3545' }}>
                          ⚠️ Unmatched Transactions: <strong>{reconciliation.payout_linking.unmatched_transactions_count || 0}</strong>
                        </span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Summary Stats */}
                <div style={{ marginBottom: '20px' }}>
                  <h3>Summary Statistics</h3>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '15px' }}>
                    <div>
                      <p><strong>Total Events:</strong> {reconciliation.total_events || 0}</p>
                      <p><strong>Total Gross:</strong> ${(reconciliation.total_gross || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
                    </div>
                    <div>
                      <p><strong>Total Fees:</strong> ${(reconciliation.total_fees || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
                      <p><strong>Total Net:</strong> ${(reconciliation.total_net || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
                    </div>
                    {reconciliation.total_payouts !== undefined && (
                      <div>
                        <p><strong>Total Payouts:</strong> {reconciliation.total_payouts}</p>
                      </div>
                    )}
                  </div>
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
              columns={['provider', 'provider_event_type', 'psp_reference', 'event_datetime', 'gross_amount', 'fee_amount', 'net_amount', 'currency', 'direction', 'payout_id', 'reconciliation_status']}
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

