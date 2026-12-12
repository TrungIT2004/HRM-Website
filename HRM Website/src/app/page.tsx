'use client';

import React from 'react';
import { useAuth } from '@/context/AuthContext';

export default function LandingPage() {
  // ponytail: token không còn trong localStorage nên phải đợi AuthContext auto-login xong
  const { currentUser, isLoading } = useAuth();

  React.useEffect(() => {
    if (isLoading) return;
    window.location.replace(currentUser ? '/home' : '/login');
  }, [currentUser, isLoading]);

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4 font-sans">
      <div className="flex flex-col items-center gap-3 text-center">
        <div className="h-8 w-8 animate-spin rounded-full border-3 border-blue-600 border-t-transparent" />
        <p className="text-xs text-slate-500 font-medium">Đang chuyển hướng...</p>
      </div>
    </div>
  );
}
