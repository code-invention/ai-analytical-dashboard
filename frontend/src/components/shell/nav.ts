import { Bot, Building2, Database, Home, LayoutDashboard, LineChart, MessageSquare, PieChart, ShieldAlert, type LucideIcon } from 'lucide-react';
import type { LinkProps } from '@tanstack/react-router';
import type { Me } from '@/api/me';
import { strings } from '@/strings';
import { mappingStrings, peopleStrings, projectStrings } from '@/features/mapping/strings';
import { aiStrings } from '@/features/admin/ai/strings';
import { riskStrings } from '@/features/risk/strings';
import { dataSourcesStrings } from '@/features/data-sources/strings';

export type NavGroupId = 'workspace' | 'clients' | 'admin';

// The sidebar shows the groups in this order; a group with no visible item is left out.
export const navGroups: { id: NavGroupId; label: string }[] = [
  { id: 'workspace', label: strings.navGroupWorkspace },
  { id: 'clients', label: strings.navGroupClients },
  { id: 'admin', label: strings.navGroupAdmin },
];

export interface NavItem {
  label: string;
  group: NavGroupId;
  to: LinkProps['to'];
  icon: LucideIcon;
  // The Dashboards item stays current on /dashboards/<id> but not on the overview.
  isActive: (pathname: string) => boolean;
  // Hidden when it returns false; the API behind the page is Management only.
  visible?: (user: Me | null) => boolean;
}

const prefix = (path: string) => (pathname: string) => pathname === path || pathname.startsWith(`${path}/`);

// One array drives the sidebar and the breadcrumbs: a new page is one line here.
export const navItems: NavItem[] = [
  { label: strings.navHome, group: 'workspace', to: '/', icon: Home, isActive: (p) => p === '/' },
  {
    label: strings.navOverview,
    group: 'workspace',
    to: '/dashboards/overview',
    icon: PieChart,
    isActive: (p) => p === '/dashboards/overview',
  },
  {
    label: strings.navDashboards,
    group: 'workspace',
    to: '/dashboards',
    icon: LayoutDashboard,
    isActive: (p) => prefix('/dashboards')(p) && p !== '/dashboards/overview',
  },
  { label: strings.navMetrics, group: 'workspace', to: '/metrics', icon: LineChart, isActive: prefix('/metrics') },
  { label: strings.navChat, group: 'workspace', to: '/chat', icon: MessageSquare, isActive: prefix('/chat') },
  {
    label: strings.navClients,
    group: 'clients',
    to: '/clients',
    icon: Building2,
    isActive: prefix('/clients'),
    visible: (user) => !!user?.roles.includes('management'),
  },
  {
    label: riskStrings.title,
    group: 'clients',
    to: '/settings/risk',
    icon: ShieldAlert,
    isActive: prefix('/settings/risk'),
    visible: (user) => !!user?.roles.includes('management'),
  },
  {
    label: dataSourcesStrings.title,
    group: 'admin',
    to: '/admin/data-sources',
    icon: Database,
    isActive: prefix('/admin/data-sources'),
    // An Admin connects the tools there; a Management user uploads files there.
    visible: (user) => !!user?.roles.some((role) => role === 'admin' || role === 'management'),
  },
  {
    // The AI usage, the AI caps and the audit log on one page.
    label: aiStrings.title,
    group: 'admin',
    to: '/admin/ai',
    icon: Bot,
    isActive: prefix('/admin/ai'),
    visible: (user) => !!user?.roles.includes('admin'),
  },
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
  if (pathname.startsWith('/clients/')) return [home, { label: strings.navClients, to: '/clients' }, { label: strings.crumbClient }];
  if (pathname === '/admin/mapping/clients') return [home, { label: mappingStrings.title }];
  if (pathname === '/admin/mapping/projects') return [home, { label: projectStrings.title }];
  if (pathname === '/admin/mapping/people') return [home, { label: peopleStrings.title }];
  if (pathname === '/no-access') return [home, { label: strings.noAccessTitle }];
  const item = navItems.find((i) => i.isActive(pathname));
  return item ? [home, { label: item.label }] : [home];
}
