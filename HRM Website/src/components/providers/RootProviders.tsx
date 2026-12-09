'use client';

import React, { ReactNode } from 'react';
import { NotificationProvider } from './NotificationProvider';
import { NotificationToasts } from '@/components/ui/NotificationToasts';

export function RootProviders({ children }: { children: ReactNode }) {
  return (
    <NotificationProvider>
      {children}
      <NotificationToasts />
    </NotificationProvider>
  );
}