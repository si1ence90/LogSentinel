/**
 * 文件上传组件
 */
'use client';

import { useState, useRef } from 'react';
import { Upload, X, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';
import { api } from '@/lib/api';
import { cn } from '@/lib/utils';

interface FileUploadProps {
  onUploadSuccess?: (filename: string, jobId: number) => void;
  onUploadError?: (error: string) => void;
  className?: string;
}

export function FileUpload({
  onUploadSuccess,
  onUploadError,
  className,
}: FileUploadProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<{
    type: 'success' | 'error' | null;
    message: string;
  }>({ type: null, message: '' });
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = async (file: File) => {
    // 验证文件类型
    if (!file.name.endsWith('.log')) {
      setUploadStatus({
        type: 'error',
        message: '只支持 .log 文件',
      });
      onUploadError?.('只支持 .log 文件');
      return;
    }

    // 验证文件大小（限制 1GB）
    const maxSize = 1024 * 1024 * 1024; // 1GB
    if (file.size > maxSize) {
      setUploadStatus({
        type: 'error',
        message: '文件大小不能超过 1GB',
      });
      onUploadError?.('文件大小不能超过 1GB');
      return;
    }

    setIsUploading(true);
    setUploadStatus({ type: null, message: '' });

    try {
      // 使用 api.uploadLogFile 确保包含 session_id
      const result = await api.uploadLogFile(file);
      setUploadStatus({
        type: 'success',
        message: result.message || '文件上传成功，分析任务已启动',
      });
      onUploadSuccess?.(result.filename, result.job_id);

      // 3秒后清除成功消息
      setTimeout(() => {
        setUploadStatus({ type: null, message: '' });
      }, 3000);
    } catch (error: any) {
      const errorMessage = error.message || '上传失败，请重试';
      setUploadStatus({
        type: 'error',
        message: errorMessage,
      });
      onUploadError?.(errorMessage);
    } finally {
      setIsUploading(false);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);

    const file = e.dataTransfer.files[0];
    if (file) {
      handleFileSelect(file);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFileSelect(file);
    }
  };

  const handleClick = () => {
    fileInputRef.current?.click();
  };

  return (
    <div className={cn('space-y-2', className)}>
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={handleClick}
        className={cn(
          'relative border-2 border-dashed rounded-lg p-6 cursor-pointer transition-colors',
          isDragging
            ? 'border-blue-500 bg-blue-500/10'
            : 'border-zinc-700 hover:border-zinc-600 bg-zinc-900/50',
          isUploading && 'pointer-events-none opacity-50'
        )}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".log"
          onChange={handleFileInputChange}
          className="hidden"
          disabled={isUploading}
        />

        <div className="flex flex-col items-center justify-center space-y-3">
          {isUploading ? (
            <>
              <Loader2 className="h-8 w-8 text-blue-500 animate-spin" />
              <div className="text-center">
                <p className="text-sm font-medium text-white">上传中...</p>
                <p className="text-xs text-zinc-400 mt-1">请稍候</p>
              </div>
            </>
          ) : (
            <>
              <Upload className="h-8 w-8 text-zinc-400" />
              <div className="text-center">
                <p className="text-sm font-medium text-white">
                  点击或拖拽文件到此处上传
                </p>
                <p className="text-xs text-zinc-400 mt-1">
                  支持 .log 文件，最大 1GB
                </p>
              </div>
            </>
          )}
        </div>
      </div>

      {/* 上传状态提示 */}
      {uploadStatus.type && (
        <div
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-lg text-sm',
            uploadStatus.type === 'success'
              ? 'bg-green-500/10 text-green-400 border border-green-500/20'
              : 'bg-red-500/10 text-red-400 border border-red-500/20'
          )}
        >
          {uploadStatus.type === 'success' ? (
            <CheckCircle className="h-4 w-4" />
          ) : (
            <AlertCircle className="h-4 w-4" />
          )}
          <span>{uploadStatus.message}</span>
        </div>
      )}
    </div>
  );
}

