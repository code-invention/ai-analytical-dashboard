import { makeRouter } from '@/router';

// The Client 360 page (/clients/$id) shows client records; it is not a client-role page.
const INACTIVE_ROLES = ['employee', 'team-lead', 'team_lead', 'client'];

describe('inactive roles', () => {
  it('[REQ-054] has no route or page for the employee, team lead or client role', () => {
    const paths = Object.values(makeRouter().routesById).map((route) =>
      route.fullPath.toLowerCase(),
    );
    expect(paths.length).toBeGreaterThan(1);
    for (const role of INACTIVE_ROLES) {
      expect(paths.filter((path) => path !== '/clients/$id' && path.includes(role))).toEqual([]);
    }
  });
});
