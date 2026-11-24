import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { apiFetch, setCsrfToken } from '@/api/client';
import { Button } from '@/components/ui/button';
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
      <Button variant="outline" onClick={() => void signOut()}>
        {strings.signOut}
      </Button>
      {failed && <span role="alert">{strings.signOutFailed}</span>}
    </>
  );
}
