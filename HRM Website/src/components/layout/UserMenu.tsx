'use client';

import React, { useState } from 'react';
import Link from 'next/link';

interface UserMenuProps {
  currentUser: {
    fullName: string;
    email: string;
    job?: string;
    employeeCode?: string;
    department?: string;
    lastName?: string;
  };
  onLogout: () => void;
  menuItems?: React.ReactNode;
  children?: React.ReactNode;
  theme?: 'light' | 'dark';
  avatarSize?: 'sm' | 'md';
}

export function UserMenu({
  currentUser,
  onLogout,
  menuItems,
  children,
  theme = 'light',
  avatarSize = 'md',
}: UserMenuProps) {
  const [open, setOpen] = useState(false);
  const initials = currentUser.lastName?.[0] || currentUser.fullName?.[0] || 'U';

  const avatarClasses = theme === 'dark'
    ? 'h-8 w-8 rounded-xl bg-blue-500 text-white font-bold text-xs flex items-center justify-center ring-2 ring-white/30 shadow-md'
    : 'h-9 w-9 rounded-xl bg-blue-100 text-blue-800 font-bold text-sm ring-1 ring-blue-500/20';

  const dropdownClasses = theme === 'dark'
    ? 'absolute right-0 mt-2 w-64 rounded-2xl bg-slate-900/95 border border-white/15 text-white p-2 shadow-2xl backdrop-blur-xl z-50'
    : 'absolute right-0 mt-2 w-72 rounded-2xl bg-white p-2.5 shadow-xl ring-1 ring-black/5 z-50';

  const headerClasses = theme === 'dark'
    ? 'p-3 border-b border-white/10'
    : 'px-3 py-2.5 border-b border-slate-100';

  const nameClasses = theme === 'dark'
    ? 'text-xs font-bold text-white truncate'
    : 'text-sm font-bold text-slate-900 truncate';

  const emailClasses = theme === 'dark'
    ? 'text-[11px] text-slate-400 truncate'
    : 'text-xs text-slate-500 truncate';

  const itemClasses = theme === 'dark'
    ? 'flex items-center gap-2.5 px-3 py-2 rounded-xl text-slate-300 hover:text-white hover:bg-white/10 transition'
    : 'flex items-center gap-2.5 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 rounded-xl transition';

  const logoutClasses = theme === 'dark'
    ? 'flex w-full items-center gap-2.5 px-3 py-2 rounded-xl text-red-400 hover:text-red-300 hover:bg-red-500/10 transition text-xs font-medium cursor-pointer'
    : 'flex w-full items-center gap-2.5 px-3 py-2 text-xs font-medium text-red-600 hover:bg-red-50 rounded-xl transition cursor-pointer';

  return (
    <div className="relative">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 p-1 rounded-xl transition cursor-pointer"
      >
        <div className={avatarClasses}>
          {initials}
        </div>
        <div className={theme === 'dark' ? 'hidden lg:block text-left text-xs leading-tight' : 'hidden text-left md:block leading-tight'}>
          <p className={nameClasses}>{currentUser.fullName}</p>
          <p className={emailClasses}>{currentUser.job || currentUser.department || 'Nhân viên'}</p>
        </div>
        {theme === 'dark' && <span className="w-3.5 h-3.5 text-white/60 hidden sm:block">▾</span>}
      </button>

      {open && (
        <div className={dropdownClasses}>
          <div className={headerClasses}>
            <p className={nameClasses}>{currentUser.fullName}</p>
            <p className={emailClasses}>{currentUser.email}</p>
            {theme === 'light' && (
              <div className="mt-2 flex items-center justify-between">
                <span className="inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold border bg-indigo-100 text-indigo-700 border-indigo-200">
                  Quản trị Hệ thống
                </span>
                <span className="text-[11px] font-mono text-slate-400">{currentUser.employeeCode}</span>
              </div>
            )}
          </div>

          {children || menuItems}

          <div className="pt-1.5 border-t border-slate-100">
            <button
              onClick={() => { setOpen(false); onLogout(); }}
              className={logoutClasses}
            >
              <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 16l4-4m0 0l-4-4m4 4H7" />
              </svg>
              {theme === 'dark' ? 'Đăng xuất' : 'Đăng xuất khỏi hệ thống'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}