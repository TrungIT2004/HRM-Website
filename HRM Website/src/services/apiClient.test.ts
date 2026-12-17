import { describe, it, expect, vi, afterEach } from 'vitest';
import { apiClient } from './apiClient';

// Hồi quy: hard reload /documents → effect fetch trước khi auto-login xong, token RAM = null.
// 401 lúc đó từng bị bỏ qua vì code chỉ refresh khi đã có token → toast "Mã lỗi 401".
describe('apiClient request 401 khi chưa có access token', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('tự auto-login rồi gọi lại request kèm token mới', async () => {
    const calls: { url: string; auth: string | null }[] = [];
    const json = (status: number, body: unknown) =>
      new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

    vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit) => {
      const href = String(url);
      calls.push({ url: href, auth: new Headers(init.headers).get('Authorization') });
      if (href.includes('/auth/auto-login')) return json(200, { accessToken: 'new-token' });
      const docCalls = calls.filter(c => c.url.includes('/api/ai/documents')).length;
      return docCalls === 1 ? json(401, {}) : json(200, { documents: [] });
    }));

    await expect(apiClient.get('/api/ai/documents')).resolves.toEqual({ documents: [] });
    expect(calls.map(c => c.url)).toEqual(['/api/ai/documents', '/auth/auto-login', '/api/ai/documents']);
    expect(calls[2].auth).toBe('Bearer new-token');
  });
});
