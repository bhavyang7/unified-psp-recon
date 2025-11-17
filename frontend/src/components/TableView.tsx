import { useState, useEffect } from 'react';

interface TableViewProps {
  data: any[];
  columns: string[];
  loadData?: () => Promise<any[]>;
}

export default function TableView({ data: initialData, columns, loadData }: TableViewProps) {
  const [data, setData] = useState(initialData);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (loadData) {
      setLoading(true);
      loadData()
        .then((result) => {
          setData(result);
        })
        .catch((error) => {
          console.error('Error loading table data:', error);
        })
        .finally(() => {
          setLoading(false);
        });
    } else {
      setData(initialData);
    }
  }, [initialData, loadData]);

  if (loading) {
    return <div className="loading">Loading table data...</div>;
  }

  if (data.length === 0) {
    return <p className="empty-state">No data available</p>;
  }

  const formatValue = (value: any): string => {
    if (value === null || value === undefined) return 'N/A';
    if (typeof value === 'number') {
      if (Math.abs(value) >= 1000) {
        return value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      }
      return value.toString();
    }
    if (typeof value === 'object') return JSON.stringify(value);
    return String(value);
  };

  return (
    <div className="table-container">
      <table className="data-table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col}>{col.replace(/_/g, ' ').toUpperCase()}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, idx) => (
            <tr key={idx}>
              {columns.map((col) => (
                <td key={col}>{formatValue(row[col])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

