import { makeRouter } from '@/router';

// The Clients pages (/clients, /clients/$id) show client records; it is not a client-role page.
const INACTIVE_ROLES = ['employee', 'team-lead', 'team_lead', 'client'];

describe('inactive roles', () => {
  it('[REQ-054] has no route or page for the employee, team lead or client role', () => {
    const paths = Object.values(makeRouter().routesById).map((route) =>
      route.fullPath.toLowerCase(),
    );
    expect(paths.length).toBeGreaterThan(1);
    for (const role of INACTIVE_ROLES) {
      expect(paths.filter((path) => !['/clients', '/clients/$id'].includes(path) && path.includes(role))).toEqual([]);
    }
  });
});
