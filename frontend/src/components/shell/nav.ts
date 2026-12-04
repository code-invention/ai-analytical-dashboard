import { Home, LayoutDashboard, LineChart, MessageSquare, PieChart, type LucideIcon } from 'lucide-react';
import type { LinkProps } from '@tanstack/react-router';
import { strings } from '@/strings';

export interface NavItem {
  label: string;
  to: LinkProps['to'];
  icon: LucideIcon;
  // The Dashboards item stays current on /dashboards/<id> but not on the overview.
  isActive: (pathname: string) => boolean;
}

const prefix = (path: string) => (pathname: string) => pathname === path || pathname.startsWith(`${path}/`);

// One array drives the sidebar and the breadcrumbs: a new page is one line here.
export const navItems: NavItem[] = [
  { label: strings.navHome, to: '/', icon: Home, isActive: (p) => p === '/' },
  {
    label: strings.navOverview,
    to: '/dashboards/overview',
    icon: PieChart,
    isActive: (p) => p === '/dashboards/overview',
  },
  {
    label: strings.navDashboards,
    to: '/dashboards',
    icon: LayoutDashboard,
    isActive: (p) => prefix('/dashboards')(p) && p !== '/dashboards/overview',
  },
  { label: strings.navMetrics, to: '/metrics', icon: LineChart, isActive: prefix('/metrics') },
  { label: strings.navChat, to: '/chat', icon: MessageSquare, isActive: prefix('/chat') },
];

export interface Crumb {
  label: string;
  to?: LinkProps['to'];
}

export function crumbsFor(pathname: string): Crumb[] {
  if (pathname === '/') return [{ label: strings.navHome }];
  const home: Crumb = { label: strings.navHome, to: '/' };
  if (pathname === '/dashboards/overview') {
    return [home, { label: strings.navDashboards, to: '/dashboards' }, { label: strings.navOverview }];
  }
  if (pathname.startsWith('/dashboards/')) {
    return [home, { label: strings.navDashboards, to: '/dashboards' }, { label: strings.crumbDashboard }];
  }
  if (pathname.startsWith('/clients/')) return [home, { label: strings.crumbClient }];
  if (pathname === '/no-access') return [home, { label: strings.noAccessTitle }];
  const item = navItems.find((i) => i.isActive(pathname));
  return item ? [home, { label: item.label }] : [home];
}
