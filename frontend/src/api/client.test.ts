import { apiFetch, loginUrl, setCsrfToken, ApiError } from './client';

const assign = vi.fn();

function reply(status: number, body: unknown = {}) {
  return { ok: status < 400, status, json: async () => body };
}

type Call = [string, RequestInit | undefined];
function csrfHeader(call: Call) {
  return new Headers(call[1]?.headers).get('X-CSRF-Token');
}

beforeEach(() => {
  setCsrfToken(null);
  assign.mockReset();
  vi.stubGlobal('location', { pathname: '/reports', search: '?week=3', assign });
});
afterEach(() => vi.unstubAllGlobals());

describe('api client', () => {
  it('[REQ-050] goes to the login URL with the current path as returnTo on a 401', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply(401)));
    await expect(apiFetch('/api/me')).rejects.toBeInstanceOf(ApiError);
    expect(assign).toHaveBeenCalledWith('/api/auth/login?returnTo=%2Freports%3Fweek%3D3');
  });

  it('[REQ-050] builds a same-origin relative returnTo', () => {
    expect(loginUrl('/a b')).toBe('/api/auth/login?returnTo=%2Fa%20b');
  });

  it('[REQ-068] sends no CSRF header on a read', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => reply(200) as unknown as Response);
    vi.stubGlobal('fetch', fetchMock);
    await apiFetch('/api/me');
    expect(csrfHeader(fetchMock.mock.calls[0] as unknown as Call)).toBeNull();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('[REQ-068] fetches the CSRF token once and sends it on every write', async () => {
    const fetchMock = vi.fn(async (...args: [string, RequestInit?]) =>
      args[0] === '/api/auth/csrf' ? reply(200, { token: 'tok-1' }) : reply(204),
    );
    vi.stubGlobal('fetch', fetchMock);
    await apiFetch('/api/x', { method: 'POST' });
    await apiFetch('/api/y', { method: 'delete' });
    const calls = fetchMock.mock.calls as Call[];
    expect(calls.filter(([p]) => p === '/api/auth/csrf')).toHaveLength(1);
    expect(calls.filter(([p]) => p !== '/api/auth/csrf').map(csrfHeader)).toEqual(['tok-1', 'tok-1']);
  });

  it('[REQ-068] uses a token set after a tenant switch and keeps it out of web storage', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => reply(200) as unknown as Response);
    vi.stubGlobal('fetch', fetchMock);
    setCsrfToken('tok-2');
    await apiFetch('/api/x', { method: 'PUT' });
    expect(csrfHeader(fetchMock.mock.calls[0] as unknown as Call)).toBe('tok-2');
    expect(localStorage.length + sessionStorage.length).toBe(0);
  });

  it('[REQ-050] goes to login when the CSRF token request returns 401', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply(401)));
    await expect(apiFetch('/api/x', { method: 'POST' })).rejects.toBeInstanceOf(ApiError);
    expect(assign).toHaveBeenCalledTimes(1);
  });

  it('[REQ-068] fails without a write when the CSRF token request fails', async () => {
    const fetchMock = vi.fn(async () => reply(500));
    vi.stubGlobal('fetch', fetchMock);
    await expect(apiFetch('/api/x', { method: 'POST' })).rejects.toMatchObject({ status: 500 });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('[REQ-068] shares one token request between concurrent writes', async () => {
    const fetchMock = vi.fn(async (...args: [string, RequestInit?]) =>
      args[0] === '/api/auth/csrf' ? reply(200, { token: 'tok-1' }) : reply(204),
    );
    vi.stubGlobal('fetch', fetchMock);
    await Promise.all([apiFetch('/api/x', { method: 'POST' }), apiFetch('/api/y', { method: 'PUT' })]);
    expect((fetchMock.mock.calls as Call[]).filter(([p]) => p === '/api/auth/csrf')).toHaveLength(1);
  });

  it('[REQ-068] refetches the token and retries a write once after a 403', async () => {
    let tokens = 0;
    let writes = 0;
    const fetchMock = vi.fn(async (...args: [string, RequestInit?]) => {
      if (args[0] === '/api/auth/csrf') return reply(200, { token: `tok-${++tokens}` });
      return reply(++writes === 1 ? 403 : 204);
    });
    vi.stubGlobal('fetch', fetchMock);
    const response = await apiFetch('/api/x', { method: 'POST' });
    expect(response.status).toBe(204);
    const writeCalls = (fetchMock.mock.calls as Call[]).filter(([p]) => p === '/api/x');
    expect(writeCalls.map(csrfHeader)).toEqual(['tok-1', 'tok-2']);
  });

  it('[REQ-068] returns the 403 when the retry is refused too', async () => {
    const fetchMock = vi.fn(async (...args: [string, RequestInit?]) =>
      args[0] === '/api/auth/csrf' ? reply(200, { token: 't' }) : reply(403),
    );
    vi.stubGlobal('fetch', fetchMock);
    expect((await apiFetch('/api/x', { method: 'POST' })).status).toBe(403);
    expect((fetchMock.mock.calls as Call[]).filter(([p]) => p === '/api/x')).toHaveLength(2);
  });

  it('[REQ-068] does not retry a 403 on a read', async () => {
    const fetchMock = vi.fn(async () => reply(403));
    vi.stubGlobal('fetch', fetchMock);
    expect((await apiFetch('/api/me')).status).toBe(403);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
