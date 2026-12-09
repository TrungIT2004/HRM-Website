'use client';

import React, { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { X, Calendar, Clock, UserX, Package, Wrench } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import { vi } from 'date-fns/locale';
import { useNotifications } from '@/components/providers/NotificationProvider';
import { Notification, NotificationType } from '@/types';

const typeIcons = {
  LEAVE: Calendar,
  OVERTIME: Clock,
  RESIGNATION: UserX,
  ASSET: Package,
  IT_TICKET: Wrench,
} as const;

const typeColors = {
  LEAVE: 'bg-blue-100 text-blue-600 border-blue-200',
  OVERTIME: 'bg-amber-100 text-amber-600 border-amber-200',
  RESIGNATION: 'bg-red-100 text-red-600 border-red-200',
  ASSET: 'bg-purple-100 text-purple-600 border-purple-200',
  IT_TICKET: 'bg-emerald-100 text-emerald-600 border-emerald-200',
} as const;

function getTypeIcon(type: NotificationType) {
  return typeIcons[type];
}

function getTypeColor(type: NotificationType) {
  return typeColors[type];
}

function routeFor(referenceType: string, referenceId: string): string {
  switch (referenceType) {
    case 'LEAVE_REQUEST':
      return `/leave/requests/${referenceId}`;
    case 'OVERTIME_RECORD':
      return `/overtime/requests/${referenceId}`;
    case 'RESIGNATION_REQUEST':
      return `/resignations/${referenceId}`;
    case 'ASSET_REQUEST':
      return `/assets/requests/${referenceId}`;
    case 'IT_TICKET':
      return `/it/tickets/${referenceId}`;
    default:
      return '/notifications';
  }
}

interface ToastItem {
  notification: Notification;
  id: number;
}

function Toast({ toast, onRemove, onClick }: { toast: ToastItem; onRemove: (id: number) => void; onClick: () => void }) {
  const popoverRef = useRef<HTMLDivElement>(null);
  const timerRef = useRef<any>(undefined);

  useEffect(() => {
    const el = popoverRef.current;
    if (el && 'showPopover' in el) {
      (el as HTMLElement & { showPopover: () => void }).showPopover();
    }
    timerRef.current = setTimeout(() => onRemove(toast.id), 5000);
    return () => { if (timerRef.current) clearTimeout(timerRef.current); };
  }, []);

  const handleClose = (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    onRemove(toast.id);
  };

  const handleMouseEnter = () => {
    if (timerRef.current) clearTimeout(timerRef.current);
  };

  const handleMouseLeave = () => {
    timerRef.current = setTimeout(() => onRemove(toast.id), 3000);
  };

  const Icon = getTypeIcon(toast.notification.type);

  return (
    <div
      ref={popoverRef}
      popover="auto"
      onClick={onClick}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      className={`flex items-start gap-3 w-96 ${getTypeColor(toast.notification.type)} rounded-xl border shadow-xl p-3 animate-in slide-in-from-right-4`}
      role="alert"
      aria-live="polite"
    >
      <Icon className="h-5 w-5 shrink-0 mt-0.5" />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold text-slate-900">{toast.notification.title}</p>
        <p className="mt-0.5 text-sm text-slate-600 line-clamp-2">{toast.notification.body}</p>
        <p className="mt-1.5 text-xs text-slate-400">
          {formatDistanceToNow(new Date(toast.notification.createdAt), { addSuffix: true, locale: vi })}
        </p>
      </div>
      <button
        onClick={handleClose}
        className="shrink-0 p-1 rounded-lg hover:bg-white/50 transition-colors"
        aria-label="Đóng"
      >
        <X className="h-4 w-4 text-slate-500" />
      </button>
    </div>
  );
}

export function NotificationToasts() {
  const { notifications, markRead, isConnected } = useNotifications();
  const router = useRouter();
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastIdCounter = useRef(0);
  const processedNotificationsRef = useRef<Set<string>>(new Set());

  const isOnDetailPage = (notification: Notification) => {
    if (typeof window === 'undefined') return false;
    const path = window.location.pathname;
    const detailPath = routeFor(notification.referenceType, notification.referenceId);
    return path === detailPath || path.startsWith(detailPath + '/');
  };

  useEffect(() => {
    if (!isConnected) return;

    for (const notification of notifications) {
      if (processedNotificationsRef.current.has(notification.notificationId)) continue;
      if (isOnDetailPage(notification)) continue;

      if (toasts.length < 3) {
        const newToast: ToastItem = {
          notification,
          id: ++toastIdCounter.current,
        };
        setToasts(prev => [...prev, newToast]);
        processedNotificationsRef.current.add(notification.notificationId);
      }
    }
  }, [notifications, isConnected, toasts.length]);

  const removeToast = (id: number) => {
    setToasts(prev => prev.filter(t => t.id !== id));
  };

  const handleToastClick = async (toast: ToastItem) => {
    if (!toast.notification.readAt) {
      await markRead(toast.notification.notificationId);
    }
    router.push(routeFor(toast.notification.referenceType, toast.notification.referenceId));
    removeToast(toast.id);
  };

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-[100] flex flex-col-reverse gap-2 pointer-events-none">
      {toasts.map((toast) => (
        <Toast
          key={toast.id}
          toast={toast}
          onRemove={removeToast}
          onClick={() => handleToastClick(toast)}
        />
      ))}
    </div>
  );
}