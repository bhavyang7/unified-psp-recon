import { useState, useRef } from 'react';
import { uploadFile, uploadMultipleFiles } from '../lib/api';

interface FileUploaderProps {
  onUploaded: () => void;
}

export default function FileUploader({ onUploaded }: FileUploaderProps) {
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files;
    if (!files || files.length === 0) return;

    setUploading(true);
    setMessage(null);

    try {
      if (files.length === 1) {
        // Single file upload
        const result = await uploadFile(files[0]);
        setMessage(`✅ ${result.message} (${result.records_imported} records imported)`);
      } else {
        // Multiple file upload
        const fileArray = Array.from(files);
        const result = await uploadMultipleFiles(fileArray);
        
        if (result.success) {
          setMessage(`✅ ${result.message} - ${result.files_processed} file(s) processed, ${result.total_records_imported} total records`);
        } else {
          const successMsg = `${result.files_processed} file(s) processed successfully (${result.total_records_imported} records)`;
          const errorMsg = result.errors.length > 0 
            ? ` ${result.errors.length} file(s) failed: ${result.errors.map(e => e.filename).join(', ')}`
            : '';
          setMessage(`⚠️ ${successMsg}${errorMsg}`);
        }
      }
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
    const files = event.dataTransfer.files;
    if (!files || files.length === 0) return;

    setUploading(true);
    setMessage(null);

    try {
      if (files.length === 1) {
        // Single file upload
        const result = await uploadFile(files[0]);
        setMessage(`✅ ${result.message} (${result.records_imported} records imported)`);
      } else {
        // Multiple file upload
        const fileArray = Array.from(files);
        const result = await uploadMultipleFiles(fileArray);
        
        if (result.success) {
          setMessage(`✅ ${result.message} - ${result.files_processed} file(s) processed, ${result.total_records_imported} total records`);
        } else {
          const successMsg = `${result.files_processed} file(s) processed successfully (${result.total_records_imported} records)`;
          const errorMsg = result.errors.length > 0 
            ? ` ${result.errors.length} file(s) failed: ${result.errors.map(e => e.filename).join(', ')}`
            : '';
          setMessage(`⚠️ ${successMsg}${errorMsg}`);
        }
      }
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
          multiple
          onChange={handleFileSelect}
          style={{ display: 'none' }}
        />
        <p>📁 Drag & drop CSV files here (multiple files supported), or</p>
        <button
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          className="upload-btn"
        >
          {uploading ? 'Uploading...' : 'Browse Files'}
        </button>
        <p className="upload-hint">
          Supported: Stripe (balance_change_from_activity, payouts, ending_balance_reconciliation, fees) and Adyen (settlement detail reports)
        </p>
      </div>
      {message && (
        <div className={`message ${
          message.startsWith('✅') ? 'success' : 
          message.startsWith('⚠️') ? 'warning' : 
          'error'
        }`}>
          {message}
        </div>
      )}
    </div>
  );
}

