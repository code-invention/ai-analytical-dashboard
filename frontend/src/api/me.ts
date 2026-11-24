import { useQuery } from '@tanstack/react-query';
import { apiJson } from './client';

export type Role = string;
export interface Tenant {
  id: string;
  name: string;
}
export interface Me {
  userId: string;
  name?: string;
  email?: string;
  activeTenant: Tenant;
  roles: Role[];
  tenants: (Tenant & { roles: Role[] })[];
}
export type MeResponse = Me | { access: 'none' };

export function hasNoAccess(me: MeResponse): me is { access: 'none' } {
  return 'access' in me;
}

export const meQueryKey = ['me'] as const;

export function useMe() {
  return useQuery({ queryKey: meQueryKey, queryFn: () => apiJson<MeResponse>('/api/me'), retry: false });
}
