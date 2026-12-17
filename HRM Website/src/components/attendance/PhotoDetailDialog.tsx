'use client';

import React, { useEffect, useRef, useState } from 'react';
import { X, Maximize2, Eye, ImageIcon } from 'lucide-react';
import { assetService } from '@/services/assetService';

interface PhotoDetailDialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  employeeName: string;
  employeeCode: string;
  date: string; // YYYY-MM-DD
  clockInTime?: string; // HH:mm
  clockOutTime?: string; // HH:mm
  status?: string;
  clockInPhotoUrl?: string | null;
  clockOutPhotoUrl?: string | null;
  onOpenFullscreen?: (url: string) => void;
}

export function PhotoDetailDialog({
  open,
  onClose,
  title,
  employeeName,
  employeeCode,
  date,
  clockInTime,
  clockOutTime,
  status,
  clockInPhotoUrl,
  clockOutPhotoUrl,
  onOpenFullscreen,
}: PhotoDetailDialogProps) {
  const [inImgError, setInImgError] = useState(false);
  const [outImgError, setOutImgError] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);

  // Use native modal dialog (top layer, focus trap, Esc via onCancel)
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!open || !dialog) return;
    if (!dialog.open) dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
    };
  }, [open]);

  useEffect(() => {
    setInImgError(false);
    setOutImgError(false);
  }, [open, clockInPhotoUrl, clockOutPhotoUrl]);

  if (!open) return null;

  const resolvedInUrl = clockInPhotoUrl ? assetService.resolveImage(clockInPhotoUrl) : null;
  const resolvedOutUrl = clockOutPhotoUrl ? assetService.resolveImage(clockOutPhotoUrl) : null;

  const handleOpenFullscreen = (url: string) => {
    if (onOpenFullscreen) {
      onOpenFullscreen(url);
    } else {
      window.open(url, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="m-auto w-[calc(100%-2rem)] max-w-3xl rounded-xl p-0 shadow-xl backdrop:bg-black/50"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="bg-white rounded-xl w-full max-h-[90vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-200 sticky top-0 bg-white z-10">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">{title}</h2>
            <p className="text-sm text-gray-500 mt-0.5">
              {employeeName} ({employeeCode}) • {date}
              {status && <span className="ml-2 px-2 py-0.5 text-xs bg-gray-100 text-gray-700 rounded">{status}</span>}
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors"
            aria-label="Đóng"
          >
            <X size={20} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          {/* Clock-in Photo */}
          <div>
            <h3 className="text-sm font-medium text-gray-700 mb-3 flex items-center gap-2">
              <ImageIcon size={16} className="text-gray-400" />
              Ảnh chấm công vào
              {clockInTime && <span className="text-xs text-gray-400">({clockInTime})</span>}
            </h3>
            {resolvedInUrl ? (
              <div className="relative group">
                <img
                  src={resolvedInUrl}
                  alt={`Clock-in photo for ${employeeName}`}
                  loading="lazy"
                  decoding="async"
                  className="w-full max-h-[60vh] object-contain rounded-lg border border-gray-200 cursor-zoom-in"
                  onError={() => setInImgError(true)}
                  onClick={() => handleOpenFullscreen(resolvedInUrl)}
                />
                <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleOpenFullscreen(resolvedInUrl);
                    }}
                    className="p-2 bg-white/90 backdrop-blur rounded-full shadow-lg hover:bg-white transition-colors"
                    aria-label="Xem ảnh gốc"
                  >
                    <Maximize2 size={16} className="text-gray-700" />
                  </button>
                </div>
              </div>
            ) : (
              <div className="w-full h-64 border-2 border-dashed border-gray-300 rounded-lg flex flex-col items-center justify-center text-gray-400 bg-gray-50">
                <ImageIcon size={48} className="mb-2" />
                <p className="text-center">Không có ảnh chấm công vào</p>
              </div>
            )}
            {inImgError && (
              <p className="mt-2 text-sm text-red-500 text-center">Không thể tải ảnh chấm công vào</p>
            )}
          </div>

          {/* Clock-out Photo */}
          <div>
            <h3 className="text-sm font-medium text-gray-700 mb-3 flex items-center gap-2">
              <ImageIcon size={16} className="text-gray-400" />
              Ảnh chấm công ra
              {clockOutTime && <span className="text-xs text-gray-400">({clockOutTime})</span>}
            </h3>
            {resolvedOutUrl ? (
              <div className="relative group">
                <img
                  src={resolvedOutUrl}
                  alt={`Clock-out photo for ${employeeName}`}
                  loading="lazy"
                  decoding="async"
                  className="w-full max-h-[60vh] object-contain rounded-lg border border-gray-200 cursor-zoom-in"
                  onError={() => setOutImgError(true)}
                  onClick={() => handleOpenFullscreen(resolvedOutUrl)}
                />
                <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleOpenFullscreen(resolvedOutUrl);
                    }}
                    className="p-2 bg-white/90 backdrop-blur rounded-full shadow-lg hover:bg-white transition-colors"
                    aria-label="Xem ảnh gốc"
                  >
                    <Maximize2 size={16} className="text-gray-700" />
                  </button>
                </div>
              </div>
            ) : (
              <div className="w-full h-64 border-2 border-dashed border-gray-300 rounded-lg flex flex-col items-center justify-center text-gray-400 bg-gray-50">
                <ImageIcon size={48} className="mb-2" />
                <p className="text-center">Không có ảnh chấm công ra</p>
              </div>
            )}
            {outImgError && (
              <p className="mt-2 text-sm text-red-500 text-center">Không thể tải ảnh chấm công ra</p>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-gray-200 flex justify-end gap-2">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
          >
            Đóng
          </button>
        </div>
      </div>
    </dialog>
  );
}