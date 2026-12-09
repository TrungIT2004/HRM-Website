'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useAuth } from '@/context/AuthContext';
import {
  Clock,
  Menu,
  LayoutGrid
} from 'lucide-react';

import { attendanceService } from '@/services/attendanceService';
import { NotificationBell } from '@/components/layout/NotificationBell';
import { UserMenu } from '@/components/layout/UserMenu';

interface NavbarProps {
  onToggleMobileMenu?: () => void;
  showMenuButton?: boolean;
}

export default function Navbar({ onToggleMobileMenu, showMenuButton = true }: NavbarProps) {
  const { currentUser, roleLevel, isAdmin, logout } = useAuth();
  const attendances: any[] = [];
  const isLoadingData = false;
  const [isPunching, setIsPunching] = useState(false);

  const todayStr = new Date().toISOString().split('T')[0];
  const todayRecord = attendances.find(
    a => a.userId === currentUser?.userId && a.workDate === todayStr
  );
  // Không có bản ghi hôm nay = ngày nghỉ, vì cron chỉ tạo record cho ngày làm việc.
  // Chờ nạp xong mới kết luận để không báo nhầm lúc đang tải.
  const isDayOff = !isLoadingData && !todayRecord;

  const roleLabelMap: Record<string, { label: string; color: string }> = {
    EXECUTIVE: { label: 'Ban Giám Đốc', color: 'bg-purple-100 text-purple-700 border-purple-200' },
    HR: { label: 'Quản trị Nhân sự', color: 'bg-blue-100 text-blue-700 border-blue-200' },
    MANAGER: { label: 'Trưởng phòng', color: 'bg-amber-100 text-amber-700 border-amber-200' },
    STAFF: { label: 'Nhân viên', color: 'bg-emerald-100 text-emerald-700 border-emerald-200' }
  };

  const currentRoleBadge = isAdmin && roleLevel !== 'EXECUTIVE'
    ? { label: 'Quản trị Hệ thống', color: 'bg-indigo-100 text-indigo-700 border-indigo-200' }
    : roleLabelMap[roleLevel] || roleLabelMap.STAFF;

  const handleQuickPunch = async () => {
    if (!currentUser?.userId) return;
    setIsPunching(true);
    try {
      await attendanceService.checkAttendance(currentUser.userId);
    } catch {
      // ignore
    } finally {
      setIsPunching(false);
    }
  };

  const navbarMenuItems = (
    <>
      <Link
        href="/security/password"
        onClick={() => {}}
        className="flex items-center gap-2.5 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 rounded-xl transition"
      >
        <svg className="h-4 w-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
        </svg>
        Cài đặt
      </Link>
      <Link
        href="/attendance/daily"
        onClick={() => {}}
        className="flex items-center gap-2.5 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 rounded-xl transition"
      >
        <Clock className="h-4 w-4 text-slate-400" />
        Lịch sử chấm công
      </Link>
      <Link
        href="/chat"
        onClick={() => {}}
        className="flex items-center gap-2.5 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 rounded-xl transition"
      >
        <svg className="h-4 w-4 text-purple-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
        Hỏi đáp Quy chế với AI
      </Link>
    </>
  );

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between px-4 sm:px-6 glass-nav shadow-xs">
      {/* Left: Mobile Menu Toggle + Brand */}
      <div className="flex items-center gap-3">
        {/* Mobile Hamburger Button */}
        {showMenuButton && (
        <button
          onClick={onToggleMobileMenu}
          className="md:hidden flex h-10 w-10 items-center justify-center rounded-xl text-slate-600 hover:bg-slate-100 hover:text-slate-900 transition cursor-pointer"
          aria-label="Mở menu điều hướng"
        >
          <Menu className="h-5 w-5" />
        </button>
        )}

        {/* App Switcher (9 dots / Waffle icon to return to /home) */}
        <Link
          href="/home"
          title="Quay về Cổng Ứng Dụng (/home)"
          className="flex h-9 w-9 items-center justify-center rounded-xl text-slate-600 hover:text-blue-600 hover:bg-blue-50 transition cursor-pointer"
        >
          <LayoutGrid className="h-5 w-5" />
        </Link>

        <Link href="/home" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 font-bold text-white shadow-md shadow-blue-500/20 text-sm">
            ACT
          </div>
          <div className="flex flex-col">
            <span className="text-sm sm:text-base font-bold tracking-tight text-slate-900">ACT HRM</span>
            <span className="text-[10px] text-slate-400 font-medium sm:hidden">Hệ thống Nhân sự & Chấm công</span>
          </div>
        </Link>
      </div>

      {/* Right: Quick Punch + User Profile */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Today Punch Status Indicator */}
        <div className="hidden sm:flex items-center gap-1.5 text-xs text-slate-600 bg-slate-100/80 px-2.5 py-1.5 rounded-lg border border-slate-200/60">
          <Clock className="h-3.5 w-3.5 text-slate-500" />
          <span className="hidden md:inline">Hôm nay:</span>
          {isDayOff ? (
            <span className="text-slate-500 font-medium">Ngày nghỉ</span>
          ) : todayRecord?.clockInTime ? (
            <span className="font-semibold text-emerald-600">
              Vào {todayRecord.clockInTime.slice(0, 5)}
              {todayRecord.clockOutTime && ` • Ra ${todayRecord.clockOutTime.slice(0, 5)}`}
            </span>
          ) : (
            <span className="text-amber-600 font-medium">Chưa điểm danh</span>
          )}
        </div>

        {/* Quick Punch Button for Mobile / Header — ngày nghỉ thì không cho bấm. */}
        {!isDayOff && (
        <button
          onClick={handleQuickPunch}
          disabled={isPunching}
          title="Ghi giờ vào / ra"
          className="flex sm:hidden items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 text-white shadow-xs hover:bg-blue-700 active:scale-95 transition"
        >
          <Clock className="h-3.5 w-3.5" />
          <span>{todayRecord?.clockInTime ? 'Ghi Giờ Ra' : 'Vào Ca'}</span>
        </button>
        )}

        {/* Notification Bell */}
        {currentUser && <NotificationBell />}

        {/* User Dropdown */}
        {currentUser && (
          <UserMenu
            currentUser={currentUser}
            onLogout={logout}
            menuItems={navbarMenuItems}
            theme="light"
          />
        )}
      </div>
    </header>
  );
}
