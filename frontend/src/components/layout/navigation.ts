import {
  LayoutDashboard,
  ChartNoAxesCombined,
  Building2,
  CalendarClock,
  Search,
  Wallet,
  ShieldCheck,
  FileText,
  Database,
  Settings, CircleHelp, Mail,
} from 'lucide-react'

export const navigation = [
  {
    label: 'Overview',
    path: '/',
    icon: LayoutDashboard,
  },
  {
    label: 'Cost Intelligence',
    path: '/intelligence',
    icon: ChartNoAxesCombined,
  },
  {
    label: 'Suppliers',
    path: '/suppliers',
    icon: Building2,
  },
  {
    label: 'Recurring Expenses',
    path: '/recurring',
    icon: CalendarClock,
  },
  {
    label: 'Investigations',
    path: '/investigations',
    icon: Search,
  },
  {
    label: 'Recovery',
    path: '/recovery',
    icon: Wallet,
  },
  {
    label: 'Audit Trail',
    path: '/audit',
    icon: ShieldCheck,
  },
  {
    label: 'Reports',
    path: '/reports',
    icon: FileText,
  },
  {
    label: 'Datasets',
    path: '/datasets',
    icon: Database,
  },
  { label: 'Warehouse', path: '/warehouse', icon: Database },
  {
    label: 'System',
    path: '/system',
    icon: Settings,
  },
  {label:'Help', path:'/help', icon:CircleHelp},
  {label:'Contact developer', path:'/contact', icon:Mail},
]
