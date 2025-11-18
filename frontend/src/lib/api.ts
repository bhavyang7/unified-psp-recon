/**
 * API client for unified PSP reconciliation backend.
 */
import axios from 'axios';

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface UploadResponse {
  success: boolean;
  filename: string;
  records_imported: number;
  message: string;
}

export interface MultipleUploadResponse {
  success: boolean;
  files_processed: number;
  files_failed: number;
  total_records_imported: number;
  results: Array<{
    success: boolean;
    filename: string;
    records_imported: number;
    message: string;
  }>;
  errors: Array<{
    filename: string;
    error: string;
  }>;
  message: string;
}


export interface Transaction {
  id: string;
  psp: string;
  date: string;
  amount: number;
  currency: string;
  description: string;
  reference: string;
  type: string;
  metadata: any;
}

export interface Stats {
  stripe: {
    total_events: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
    earliest_date: string | null;
    latest_date: string | null;
    currencies: number;
  };
  adyen: {
    total_events: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
    earliest_date: string | null;
    latest_date: string | null;
    currencies: number;
  };
}

export interface ReconciliationSummary {
  total_events?: number;
  total_payouts?: number;
  total_gross?: number;
  total_fees?: number;
  total_net?: number;
  currencies?: number;
  missing_payouts_count?: number;
  amount_mismatches_count?: number;
  missing_payouts?: Array<{
    id: string;
    reference: string;
    date: string;
    amount: number;
    currency: string;
  }>;
  amount_mismatches?: Array<{
    id: string;
    reference: string;
    date: string;
    gross: number;
    fee: number;
    net: number;
    difference: number;
  }>;
  providers?: Array<{
    provider: string;
    total_events: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
  }>;
  total_providers?: number;
}

export const uploadFile = async (file: File): Promise<UploadResponse> => {
  const formData = new FormData();
  formData.append('file', file);
  
  const response = await api.post<UploadResponse>('/api/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  
  return response.data;
};

export const uploadMultipleFiles = async (files: File[]): Promise<MultipleUploadResponse> => {
  const formData = new FormData();
  files.forEach(file => {
    formData.append('files', file);
  });
  
  const response = await api.post<MultipleUploadResponse>('/api/upload-multiple', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  
  return response.data;
};

export const getReconciliation = async (provider?: string): Promise<ReconciliationSummary> => {
  const params = provider ? { provider } : {};
  const response = await api.get<ReconciliationSummary>('/api/reconciliation', { params });
  return response.data;
};

export const getLedger = async (provider?: string, limit: number = 1000, offset: number = 0): Promise<Transaction[]> => {
  const params: any = { limit, offset };
  if (provider) params.provider = provider;
  const response = await api.get<Transaction[]>('/api/ledger', { params });
  return response.data;
};

export const getStats = async (): Promise<Stats> => {
  const response = await api.get<Stats>('/api/stats');
  return response.data;
};

export const exportAll = async (): Promise<Blob> => {
  const response = await api.get('/api/export', {
    responseType: 'blob',
  });
  return response.data;
};

// Analytics interfaces
export interface AnalyticsOverview {
  provider: string;
  totals: {
    total_events: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
    currencies: number;
    active_days: number;
    first_event: string | null;
    last_event: string | null;
  };
  event_types: Array<{
    type: string;
    count: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
  }>;
  direction_breakdown: Array<{
    direction: string;
    count: number;
    total_amount: number;
  }>;
  currency_breakdown: Array<{
    currency: string;
    count: number;
    total_gross: number;
    total_net: number;
  }>;
  overall?: {
    total_events: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
  };
  providers?: Array<{
    provider: string;
    total_events: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
  }>;
}

export interface TimeSeriesData {
  data: Array<{
    date: string;
    event_count: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
  }>;
  granularity: string;
}

export interface PaymentMethodAnalytics {
  data: Array<{
    payment_method: string;
    provider: string;
    count: number;
    total_gross: number;
    total_fees: number;
    total_net: number;
    avg_fee_rate: number;
  }>;
}

export interface FeesAnalysis {
  fee_breakdown: Array<{
    event_type: string;
    provider: string;
    count: number;
    total_fees: number;
    avg_fee: number;
    min_fee: number;
    max_fee: number;
    total_gross: number;
    fee_rate: number;
  }>;
}

export interface DisputesAnalytics {
  disputes: Array<{
    type: string;
    provider: string;
    count: number;
    total_amount: number;
    avg_amount: number;
    currency: string;
  }>;
  dispute_rate: number;
  total_dispute_amount: number;
}

export interface PayoutsAnalytics {
  payouts: Array<{
    date: string;
    provider: string;
    count: number;
    total_amount: number;
    avg_amount: number;
    currency: string;
  }>;
}

export interface ExceptionsSummary {
  stripe: Array<{
    type: string;
    count: number;
    total_difference: number;
  }>;
  adyen: Array<{
    type: string;
    count: number;
    total_difference: number;
  }>;
}

// Analytics API functions
export const getAnalyticsOverview = async (provider?: string): Promise<AnalyticsOverview> => {
  const params = provider ? { provider } : {};
  const response = await api.get<AnalyticsOverview>('/api/analytics/overview', { params });
  return response.data;
};

export const getTimeSeries = async (
  provider?: string,
  granularity: string = 'day',
  startDate?: string,
  endDate?: string
): Promise<TimeSeriesData> => {
  const params: any = { granularity };
  if (provider) params.provider = provider;
  if (startDate) params.start_date = startDate;
  if (endDate) params.end_date = endDate;
  const response = await api.get<TimeSeriesData>('/api/analytics/time-series', { params });
  return response.data;
};

export const getPaymentMethodAnalytics = async (provider?: string): Promise<PaymentMethodAnalytics> => {
  const params = provider ? { provider } : {};
  const response = await api.get<PaymentMethodAnalytics>('/api/analytics/payment-methods', { params });
  return response.data;
};

export const getFeesAnalysis = async (provider?: string): Promise<FeesAnalysis> => {
  const params = provider ? { provider } : {};
  const response = await api.get<FeesAnalysis>('/api/analytics/fees-analysis', { params });
  return response.data;
};

export const getDisputesAnalytics = async (provider?: string): Promise<DisputesAnalytics> => {
  const params = provider ? { provider } : {};
  const response = await api.get<DisputesAnalytics>('/api/analytics/disputes-chargebacks', { params });
  return response.data;
};

export const getPayoutsAnalytics = async (provider?: string): Promise<PayoutsAnalytics> => {
  const params = provider ? { provider } : {};
  const response = await api.get<PayoutsAnalytics>('/api/analytics/payouts-analysis', { params });
  return response.data;
};

export const getExceptionsSummary = async (provider?: string): Promise<ExceptionsSummary> => {
  const params = provider ? { provider } : {};
  const response = await api.get<ExceptionsSummary>('/api/analytics/exceptions-summary', { params });
  return response.data;
};

