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

export interface ReconciliationSummary {
  totals: Array<{
    psp: string;
    count: number;
    total: number;
    currency: string;
  }>;
  mismatches: Array<{
    psp1: string;
    psp2: string | null;
    date: string;
    amount1: number;
    amount2: number | null;
    difference: number;
    reference: string;
    description: string;
  }>;
  unmatched: Array<{
    psp: string;
    count: number;
    total: number;
  }>;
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
  psp_count: number;
  total_transactions: number;
  total_amount: number;
  earliest_date: string | null;
  latest_date: string | null;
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

export const getReconciliation = async (): Promise<ReconciliationSummary> => {
  const response = await api.get<ReconciliationSummary>('/api/reconciliation');
  return response.data;
};

export const getLedger = async (limit: number = 1000, offset: number = 0): Promise<Transaction[]> => {
  const response = await api.get<Transaction[]>('/api/ledger', {
    params: { limit, offset },
  });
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

