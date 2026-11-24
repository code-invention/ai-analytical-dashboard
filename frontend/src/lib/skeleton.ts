// Walking skeleton (AIAD-113). /api/ping is gone (AIAD-122); /health is the only check.
async function getOk(path: string): Promise<void> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path} returned ${response.status}`);
}

export async function checkSkeleton(): Promise<true> {
  await getOk('/health');
  return true;
}
