// Fetch wrapper: 401 goes to the Entra login (REQ-050); writes carry the CSRF token (REQ-068).
// The token lives in memory only, never in localStorage or sessionStorage.
const WRITE_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

let csrfToken: string | null = null;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly path: string,
  ) {
    super(`API ${status} for ${path}`);
  }
}

export function setCsrfToken(token: string | null) {
  csrfToken = token;
}

export function loginUrl(returnTo: string) {
  return `/api/auth/login?returnTo=${encodeURIComponent(returnTo)}`;
}

export function redirectToLogin() {
  const { pathname, search } = window.location;
  window.location.assign(loginUrl(pathname + search));
}

async function ensureCsrfToken(): Promise<string> {
  if (csrfToken) return csrfToken;
  const response = await fetch('/api/auth/csrf', { credentials: 'same-origin' });
  if (response.status === 401) {
    redirectToLogin();
    throw new ApiError(401, '/api/auth/csrf');
  }
  if (!response.ok) throw new ApiError(response.status, '/api/auth/csrf');
  const { token } = (await response.json()) as { token: string };
  csrfToken = token;
  return token;
}

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const method = (init.method ?? 'GET').toUpperCase();
  const headers = new Headers(init.headers);
  if (WRITE_METHODS.has(method)) headers.set('X-CSRF-Token', await ensureCsrfToken());
  const response = await fetch(path, { ...init, method, headers, credentials: 'same-origin' });
  if (response.status === 401) {
    setCsrfToken(null);
    redirectToLogin();
    throw new ApiError(401, path);
  }
  return response;
}

export async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, init);
  if (!response.ok) throw new ApiError(response.status, path);
  return (await response.json()) as T;
}
