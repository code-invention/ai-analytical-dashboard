import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { apiFetch, setCsrfToken } from '@/api/client';
import { LogOut } from 'lucide-react';
import { MenuItem } from '@/components/ui/menu';
import { strings } from '@/strings';

export function SignOutButton() {
  const queryClient = useQueryClient();
  const [failed, setFailed] = useState(false);
  async function signOut() {
    setFailed(false);
    try {
      const response = await apiFetch('/api/auth/logout', { method: 'POST' });
      if (!response.ok) throw new Error(String(response.status));
    } catch {
      setFailed(true);
      return;
    }
    setCsrfToken(null);
    queryClient.clear();
    // A fresh load of "/" gets a 401 and starts the login again.
    window.location.assign('/');
  }
  return (
    <>
      <MenuItem keepOpen onSelect={() => void signOut()}>
        <LogOut aria-hidden="true" className="size-4" strokeWidth={1.75} />
        {strings.signOut}
      </MenuItem>
      {failed && (
        <p role="alert" className="px-2 py-1 text-caption text-error-fg">
          {strings.signOutFailed}
        </p>
      )}
    </>
  );
}
