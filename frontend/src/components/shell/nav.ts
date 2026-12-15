import { BarChart3, ClipboardCheck, Building2, Upload, Database, FileX, Gauge, Home, LayoutDashboard, LineChart, MessageSquare, PieChart, ScrollText, ShieldAlert, Users, type LucideIcon } from 'lucide-react';
import type { LinkProps } from '@tanstack/react-router';
import type { Me } from '@/api/me';
import { strings } from '@/strings';
import { mappingStrings, peopleStrings, projectStrings } from '@/features/mapping/strings';
import { excludedStrings } from '@/features/excluded-pages/strings';
import { auditStrings, usageStrings, capsStrings } from '@/features/admin/ai/strings';
import { uploadStrings } from '@/features/uploads/strings';
import { riskStrings } from '@/features/risk/strings';
import { dataSourcesStrings } from '@/features/data-sources/strings';
import { onboardingStrings } from '@/features/onboarding/strings';

export interface NavItem {
  label: string;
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
  { label: strings.navHome, to: '/', icon: Home, isActive: (p) => p === '/' },
  {
    label: strings.navOverview,
    to: '/dashboards/overview',
    icon: PieChart,
    isActive: (p) => p === '/dashboards/overview',
  },
  {
    label: strings.navCapacity,
    to: '/dashboards/capacity',
    icon: Users,
    isActive: (p) => p === '/dashboards/capacity',
  },
  {
    label: strings.navDashboards,
    to: '/dashboards',
    icon: LayoutDashboard,
    isActive: (p) => prefix('/dashboards')(p) && p !== '/dashboards/overview' && p !== '/dashboards/capacity',
  },
  { label: strings.navMetrics, to: '/metrics', icon: LineChart, isActive: prefix('/metrics') },
  { label: strings.navChat, to: '/chat', icon: MessageSquare, isActive: prefix('/chat') },
  {
    label: strings.navClients,
    to: '/clients',
    icon: Building2,
    isActive: prefix('/clients'),
    visible: (user) => !!user?.roles.includes('management'),
  },
  {
    label: uploadStrings.title,
    to: '/uploads',
    icon: Upload,
    isActive: prefix('/uploads'),
    visible: (user) => !!user?.roles.includes('management'),
  },
  {
    label: riskStrings.title,
    to: '/settings/risk',
    icon: ShieldAlert,
    isActive: prefix('/settings/risk'),
    visible: (user) => !!user?.roles.includes('management'),
  },
  {
    label: onboardingStrings.title,
    to: '/admin/onboarding',
    icon: ClipboardCheck,
    isActive: prefix('/admin/onboarding'),
    visible: (user) => !!user?.roles.includes('admin'),
  },
  {
    label: dataSourcesStrings.title,
    to: '/admin/data-sources',
    icon: Database,
    isActive: prefix('/admin/data-sources'),
    visible: (user) => !!user?.roles.includes('admin'),
  },
  {
    label: excludedStrings.title,
    to: '/admin/excluded-pages',
    icon: FileX,
    isActive: prefix('/admin/excluded-pages'),
    visible: (user) => !!user?.roles.includes('admin'),
  },
  {
    label: auditStrings.title,
    to: '/admin/audit',
    icon: ScrollText,
    isActive: prefix('/admin/audit'),
    visible: (user) => !!user?.roles.includes('admin'),
  },
  {
    label: usageStrings.title,
    to: '/admin/ai-usage',
    icon: BarChart3,
    isActive: prefix('/admin/ai-usage'),
    visible: (user) => !!user?.roles.includes('admin'),
  },
  {
    label: capsStrings.title,
    to: '/admin/ai-caps',
    icon: Gauge,
    isActive: prefix('/admin/ai-caps'),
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
  if (pathname === '/dashboards/capacity') {
    return [home, { label: strings.navDashboards, to: '/dashboards' }, { label: strings.navCapacity }];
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
