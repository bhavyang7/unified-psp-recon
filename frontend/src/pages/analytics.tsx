import { useState, useEffect } from 'react';
import Head from 'next/head';
import {
  LineChart, Line, AreaChart, Area, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from 'recharts';
import {
  getAnalyticsOverview,
  getTimeSeries,
  getPaymentMethodAnalytics,
  getFeesAnalysis,
  getDisputesAnalytics,
  getPayoutsAnalytics,
  getExceptionsSummary,
  AnalyticsOverview,
  TimeSeriesData,
  PaymentMethodAnalytics,
  FeesAnalysis,
  DisputesAnalytics,
  PayoutsAnalytics,
  ExceptionsSummary
} from '../lib/api';

const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884d8', '#82ca9d'];

export default function Analytics() {
  const [selectedProvider, setSelectedProvider] = useState<string>('unified');
  const [granularity, setGranularity] = useState<string>('day');
  const [loading, setLoading] = useState(false);
  
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [timeSeries, setTimeSeries] = useState<TimeSeriesData | null>(null);
  const [paymentMethods, setPaymentMethods] = useState<PaymentMethodAnalytics | null>(null);
  const [feesAnalysis, setFeesAnalysis] = useState<FeesAnalysis | null>(null);
  const [disputes, setDisputes] = useState<DisputesAnalytics | null>(null);
  const [payouts, setPayouts] = useState<PayoutsAnalytics | null>(null);
  const [exceptions, setExceptions] = useState<ExceptionsSummary | null>(null);

  const loadAnalytics = async () => {
    setLoading(true);
    try {
      const provider = selectedProvider === 'unified' ? undefined : selectedProvider;
      const [
        overviewData,
        timeSeriesData,
        paymentMethodsData,
        feesData,
        disputesData,
        payoutsData,
        exceptionsData
      ] = await Promise.all([
        getAnalyticsOverview(provider),
        getTimeSeries(provider, granularity),
        getPaymentMethodAnalytics(provider),
        getFeesAnalysis(provider),
        getDisputesAnalytics(provider),
        getPayoutsAnalytics(provider),
        getExceptionsSummary(provider)
      ]);
      
      setOverview(overviewData);
      setTimeSeries(timeSeriesData);
      setPaymentMethods(paymentMethodsData);
      setFeesAnalysis(feesData);
      setDisputes(disputesData);
      setPayouts(payoutsData);
      setExceptions(exceptionsData);
    } catch (error: any) {
      console.error('Error loading analytics:', error);
      alert(`Error loading analytics: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, [selectedProvider, granularity]);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    }).format(value);
  };

  return (
    <>
      <Head>
        <title>Analytics Dashboard - Unified PSP Reconciliation</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>

      <main className="container" style={{ padding: '20px', maxWidth: '1400px' }}>
        <header className="header">
          <h1>📊 Analytics Dashboard</h1>
          <div style={{ display: 'flex', gap: '20px', marginTop: '20px', alignItems: 'center' }}>
            <div>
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
            <div>
              <label>Time Period: </label>
              <select
                value={granularity}
                onChange={(e) => setGranularity(e.target.value)}
                style={{ padding: '8px', fontSize: '14px', marginLeft: '10px' }}
              >
                <option value="day">Daily</option>
                <option value="week">Weekly</option>
                <option value="month">Monthly</option>
              </select>
            </div>
            <button onClick={loadAnalytics} disabled={loading} style={{ padding: '8px 16px' }}>
              {loading ? 'Loading...' : 'Refresh'}
            </button>
          </div>
        </header>

        {loading && <div className="loading">Loading analytics...</div>}

        {overview && (
          <div style={{ marginBottom: '40px' }}>
            <h2>Overview</h2>
            <div className="stats-grid">
              <div className="stat-card">
                <h3>Total Events</h3>
                <p className="stat-value">
                  {overview.totals?.total_events?.toLocaleString() || 
                   overview.overall?.total_events?.toLocaleString() || 
                   '0'}
                </p>
              </div>
              <div className="stat-card">
                <h3>Total Gross</h3>
                <p className="stat-value">
                  {formatCurrency(overview.totals?.total_gross || overview.overall?.total_gross || 0)}
                </p>
              </div>
              <div className="stat-card">
                <h3>Total Fees</h3>
                <p className="stat-value">
                  {formatCurrency(overview.totals?.total_fees || overview.overall?.total_fees || 0)}
                </p>
              </div>
              <div className="stat-card">
                <h3>Total Net</h3>
                <p className="stat-value">
                  {formatCurrency(overview.totals?.total_net || overview.overall?.total_net || 0)}
                </p>
              </div>
            </div>
            {overview.providers && overview.providers.length > 0 && (
              <div style={{ marginTop: '20px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
                <h3>Provider Breakdown</h3>
                <div className="stats-grid" style={{ marginTop: '15px' }}>
                  {overview.providers.map((p: any) => (
                    <div key={p.provider} className="stat-card">
                      <h3>{p.provider.toUpperCase()}</h3>
                      <p className="stat-value" style={{ fontSize: '1.2rem' }}>
                        {formatCurrency(p.total_net || 0)}
                      </p>
                      <p style={{ fontSize: '0.8rem', color: '#666', marginTop: '5px' }}>
                        {p.total_events?.toLocaleString() || 0} events
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {timeSeries && timeSeries.data && Array.isArray(timeSeries.data) && timeSeries.data.length > 0 && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Revenue Over Time</h2>
            <ResponsiveContainer width="100%" height={400}>
              <AreaChart data={timeSeries.data}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip formatter={(value: number) => formatCurrency(value)} />
                <Legend />
                <Area type="monotone" dataKey="total_gross" stackId="1" stroke="#8884d8" fill="#8884d8" name="Gross Revenue" />
                <Area type="monotone" dataKey="total_net" stackId="2" stroke="#82ca9d" fill="#82ca9d" name="Net Revenue" />
                <Line type="monotone" dataKey="total_fees" stroke="#ff8042" name="Fees" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}

        {overview && overview.event_types && Array.isArray(overview.event_types) && overview.event_types.length > 0 && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Event Types Breakdown</h2>
            <ResponsiveContainer width="100%" height={400}>
              <BarChart data={overview.event_types}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="type" />
                <YAxis />
                <Tooltip formatter={(value: number) => formatCurrency(value)} />
                <Legend />
                <Bar dataKey="total_gross" fill="#8884d8" name="Gross" />
                <Bar dataKey="total_net" fill="#82ca9d" name="Net" />
                <Bar dataKey="total_fees" fill="#ff8042" name="Fees" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {paymentMethods && paymentMethods.data && Array.isArray(paymentMethods.data) && paymentMethods.data.length > 0 && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Payment Methods Analysis</h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={paymentMethods.data.slice(0, 10)}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="payment_method" angle={-45} textAnchor="end" height={100} />
                  <YAxis />
                  <Tooltip formatter={(value: number) => formatCurrency(value)} />
                  <Bar dataKey="total_net" fill="#8884d8" name="Net Revenue" />
                </BarChart>
              </ResponsiveContainer>
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie
                    data={paymentMethods.data.slice(0, 6)}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ payment_method, percent }) => `${payment_method}: ${(percent * 100).toFixed(0)}%`}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="total_net"
                    nameKey="payment_method"
                  >
                    {paymentMethods.data.slice(0, 6).map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(value: number) => formatCurrency(value)} />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {feesAnalysis && feesAnalysis.fee_breakdown && Array.isArray(feesAnalysis.fee_breakdown) && feesAnalysis.fee_breakdown.length > 0 && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Fees Analysis</h2>
            <ResponsiveContainer width="100%" height={400}>
              <BarChart data={feesAnalysis.fee_breakdown}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="event_type" />
                <YAxis />
                <Tooltip formatter={(value: number) => formatCurrency(value)} />
                <Legend />
                <Bar dataKey="total_fees" fill="#ff8042" name="Total Fees" />
                <Bar dataKey="avg_fee" fill="#ffbb28" name="Avg Fee" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {disputes && disputes.disputes && Array.isArray(disputes.disputes) && disputes.disputes.length > 0 && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Disputes & Chargebacks</h2>
            <div style={{ marginBottom: '20px' }}>
              <p><strong>Dispute Rate:</strong> {disputes.dispute_rate.toFixed(2)}%</p>
              <p><strong>Total Dispute Amount:</strong> {formatCurrency(disputes.total_dispute_amount)}</p>
            </div>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={disputes.disputes}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="type" />
                <YAxis />
                <Tooltip formatter={(value: number) => formatCurrency(value)} />
                <Legend />
                <Bar dataKey="total_amount" fill="#ff4444" name="Dispute Amount" />
                <Bar dataKey="count" fill="#ff8888" name="Count" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {payouts && payouts.payouts && Array.isArray(payouts.payouts) && payouts.payouts.length > 0 && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Payouts Timeline</h2>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={payouts.payouts}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip formatter={(value: number) => formatCurrency(value)} />
                <Legend />
                <Line type="monotone" dataKey="total_amount" stroke="#8884d8" name="Payout Amount" />
                <Line type="monotone" dataKey="count" stroke="#82ca9d" name="Payout Count" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}

        {exceptions && (exceptions.stripe.length > 0 || exceptions.adyen.length > 0) && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Reconciliation Exceptions</h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
              {exceptions.stripe.length > 0 && (
                <div>
                  <h3>Stripe Exceptions</h3>
                  <ResponsiveContainer width="100%" height={250}>
                    <BarChart data={exceptions.stripe}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="type" angle={-45} textAnchor="end" height={80} />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="count" fill="#8884d8" name="Count" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              {exceptions.adyen.length > 0 && (
                <div>
                  <h3>Adyen Exceptions</h3>
                  <ResponsiveContainer width="100%" height={250}>
                    <BarChart data={exceptions.adyen}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="type" angle={-45} textAnchor="end" height={80} />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="count" fill="#82ca9d" name="Count" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>
        )}

        {overview && overview.currency_breakdown && Array.isArray(overview.currency_breakdown) && overview.currency_breakdown.length > 0 && (
          <div style={{ marginBottom: '40px', backgroundColor: 'white', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.1)' }}>
            <h2>Currency Breakdown</h2>
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={overview.currency_breakdown}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={({ currency, percent }) => `${currency}: ${(percent * 100).toFixed(0)}%`}
                  outerRadius={80}
                  fill="#8884d8"
                  dataKey="total_net"
                  nameKey="currency"
                >
                  {overview.currency_breakdown.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(value: number) => formatCurrency(value)} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        )}
      </main>
    </>
  );
}

