import { describe, it, expect, vi, afterEach } from 'vitest';
import { attendanceService } from './attendanceService';

// Hồi quy: buildQuery() đã trả về '?...', ghép thêm '?' tạo '??month=' → backend 400
// "Thiếu dữ liệu bắt buộc trong yêu cầu" khi chốt sổ bảng công.
describe('attendanceService.lockMonthlySummary', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('gọi /summary/lock với đúng một dấu ? trong query', async () => {
    const urls: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      urls.push(String(url));
      return new Response(JSON.stringify({ lockedCount: 1 }), { status: 200, headers: { 'content-type': 'application/json' } });
    }));

    await attendanceService.lockMonthlySummary(9, 2026, ['u1']);

    expect(urls[0]).toBe('/api/attendances/summary/lock?month=9&year=2026&userIds=u1');
  });
});
