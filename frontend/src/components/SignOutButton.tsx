import { useQueryClient } from '@tanstack/react-query';
import { apiFetch, setCsrfToken } from '@/api/client';
import { Button } from '@/components/ui/button';
import { strings } from '@/strings';

export function SignOutButton() {
  const queryClient = useQueryClient();
  async function signOut() {
    await apiFetch('/api/auth/logout', { method: 'POST' });
    setCsrfToken(null);
    queryClient.clear();
    // A fresh load of "/" gets a 401 and starts the login again.
    window.location.assign('/');
  }
  return (
    <Button variant="outline" onClick={() => void signOut()}>
      {strings.signOut}
    </Button>
  );
}
