import { useState, useRef } from 'react';
import { uploadFile } from '../lib/api';

interface FileUploaderProps {
  onUploaded: () => void;
}

export default function FileUploader({ onUploaded }: FileUploaderProps) {
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setMessage(null);

    try {
      const result = await uploadFile(file);
      setMessage(`✅ ${result.message} (${result.records_imported} records imported)`);
      onUploaded();
    } catch (error: any) {
      setMessage(`❌ Error: ${error.response?.data?.detail || error.message || 'Upload failed'}`);
    } finally {
      setUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleDrop = async (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    const file = event.dataTransfer.files[0];
    if (!file) return;

    setUploading(true);
    setMessage(null);

    try {
      const result = await uploadFile(file);
      setMessage(`✅ ${result.message} (${result.records_imported} records imported)`);
      onUploaded();
    } catch (error: any) {
      setMessage(`❌ Error: ${error.response?.data?.detail || error.message || 'Upload failed'}`);
    } finally {
      setUploading(false);
    }
  };

  const handleDragOver = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
  };

  return (
    <div className="uploader">
      <div
        className="upload-zone"
        onDrop={handleDrop}
        onDragOver={handleDragOver}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv"
          onChange={handleFileSelect}
          style={{ display: 'none' }}
        />
        <p>📁 Drag & drop CSV files here, or</p>
        <button
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          className="upload-btn"
        >
          {uploading ? 'Uploading...' : 'Browse Files'}
        </button>
        <p className="upload-hint">
          Supported: Stripe (balance_change_from_activity, payouts) and Adyen (settlement detail reports)
        </p>
      </div>
      {message && (
        <div className={`message ${message.startsWith('✅') ? 'success' : 'error'}`}>
          {message}
        </div>
      )}
    </div>
  );
}

