// Walking skeleton (AIAD-113): removed with /api/ping when auth lands (AIAD-122).
async function getOk(path: string): Promise<void> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path} returned ${response.status}`);
}

export async function checkSkeleton(): Promise<true> {
  await getOk('/health');
  await getOk('/api/ping');
  return true;
}
