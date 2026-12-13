import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowLeftRight,
  Building2,
  Cpu,
  FileText,
  History,
  Landmark,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  MessageSquareLock,
  Radar,
  Radio,
  ShieldAlert,
  ShieldCheck,
  UserCircle,
  Users,
  Wallet,
  X,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { Badge, Button } from '../ui/primitives';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
}

export const PortalLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout, hasRole } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isCustomer = hasRole('CUSTOMER');
  const isEmployee = hasRole(
    'BRANCH_TELLER',
    'INTERBANK_TREASURY_OFFICER',
    'SECURITY_AUDITOR',
    'ADMIN',
  );
  const isAuditorOrAdmin = hasRole('SECURITY_AUDITOR', 'ADMIN');

  const customerNav: NavItem[] = [
    { to: '/dashboard', label: 'Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: '/accounts', label: 'Accounts', icon: <Wallet className="h-4 w-4" /> },
    { to: '/transfers', label: 'Transfers', icon: <ArrowLeftRight className="h-4 w-4" /> },
    { to: '/transactions', label: 'Transactions', icon: <History className="h-4 w-4" /> },
    { to: '/beneficiaries', label: 'Beneficiaries', icon: <Users className="h-4 w-4" /> },
    { to: '/statements', label: 'Statements', icon: <FileText className="h-4 w-4" /> },
    { to: '/profile', label: 'Profile', icon: <UserCircle className="h-4 w-4" /> },
    { to: '/security', label: 'Security & Sessions', icon: <Lock className="h-4 w-4" /> },
  ];

  const employeeNav: NavItem[] = [
    { to: '/employee/dashboard', label: 'Employee Desk', icon: <Building2 className="h-4 w-4" /> },
    { to: '/employee/messages', label: 'Messages', icon: <MessageSquareLock className="h-4 w-4" /> },
    { to: '/employee/directory', label: 'Directory', icon: <Users className="h-4 w-4" /> },
    ...(hasRole('INTERBANK_TREASURY_OFFICER', 'ADMIN')
      ? [{ to: '/employee/treasury', label: 'Treasury Ops', icon: <Landmark className="h-4 w-4" /> }]
      : []),
    ...(isAuditorOrAdmin
      ? [
          { to: '/employee/security', label: 'Security Alerts', icon: <ShieldAlert className="h-4 w-4" /> },
          { to: '/employee/audit', label: 'Audit Trail', icon: <FileText className="h-4 w-4" /> },
        ]
      : []),
  ];

  const auditorNav: NavItem[] = [
    { to: '/auditor/dashboard', label: 'Security Overview', icon: <Radar className="h-4 w-4" /> },
    { to: '/auditor/live-interceptor', label: 'Live Wiretap Monitor', icon: <ShieldAlert className="h-4 w-4" /> },
    { to: '/auditor/packets', label: 'Attack & HNDL Lab', icon: <ShieldAlert className="h-4 w-4" /> },
    { to: '/auditor/events', label: 'Security Events', icon: <Activity className="h-4 w-4" /> },
    { to: '/auditor/quantum-estimator', label: 'Quantum Estimator', icon: <Cpu className="h-4 w-4" /> },
    { to: '/auditor/qkd-hybrid', label: 'QKD & Hybrid Lab', icon: <Radio className="h-4 w-4" /> },
    { to: '/auditor/cryptographic-status', label: 'PQC & Key Lifecycle', icon: <ShieldCheck className="h-4 w-4" /> },
    { to: '/auditor/audit-logs', label: 'Audit Hash-Chain', icon: <FileText className="h-4 w-4" /> },
  ];

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const firstName = user?.full_name?.split(' ')[0] ?? 'Member';
  const initials = (user?.full_name ?? 'QV')
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((n) => n[0]?.toUpperCase() ?? '')
    .join('');

  const primaryRoleLabel = user?.roles?.[0]?.replace(/_/g, ' ') ?? 'VAULT MEMBER';

  const renderNavSection = (title: string, items: NavItem[]) => (
    <div>
      <div className="px-4 mb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-white/45">
        {title}
      </div>
      <nav className="space-y-1 pr-2">
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-4 py-2.5 text-sm font-medium transition-all ${
                isActive
                  ? 'qv-nav-active rounded-l-xl font-semibold shadow-sm'
                  : 'rounded-xl text-white/75 hover:bg-white/10 hover:text-white'
              }`
            }
          >
            {item.icon}
            <span className="truncate">{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between">
      <div>
        {/* Brand header */}
        <div className="px-5 pt-6 pb-4 flex items-center justify-between">
          <Link to="/" className="font-display text-2xl font-bold tracking-tight text-white">
            Q-Vault
          </Link>
          <button
            type="button"
            className="lg:hidden rounded-lg p-1.5 text-white/70 hover:bg-white/10"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Workspace / Institution Selector Tile (Rentify style) */}
        <div className="px-4 pb-5">
          <div className="flex items-center gap-3 rounded-xl border border-white/15 bg-white/10 px-3 py-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#E4E8E3] text-[#1D4734]">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-xs font-semibold text-white">Q-Vault Core</div>
              <div className="truncate text-[11px] text-white/65">{primaryRoleLabel}</div>
            </div>
          </div>
        </div>

        <div className="space-y-5 overflow-y-auto px-2 pb-6 max-h-[calc(100vh-250px)]">
          {isCustomer && renderNavSection('Customer Banking', customerNav)}
          {isEmployee && renderNavSection('Employee Operations', employeeNav)}
          {isAuditorOrAdmin && renderNavSection('Auditor & PQC Lab', auditorNav)}
        </div>
      </div>

      {/* Bottom User Card (Rentify footer style) */}
      <div className="border-t border-white/12 p-4">
        <div className="flex items-center gap-3 rounded-xl bg-[#153627] border border-white/10 px-3 py-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#D4C4BA] font-display text-xs font-bold text-[#111613]">
            {initials || 'QV'}
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-xs font-semibold text-white">{user?.full_name}</div>
            <div className="truncate text-[11px] text-white/60">{user?.email}</div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign Out"
            className="rounded-lg p-1.5 text-white/70 hover:bg-white/10 hover:text-[#E09B6B] transition-colors cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#1D4734] text-[#111613] flex">
      {/* Desktop Deep Forest Pine Sidebar */}
      <aside className="hidden lg:flex w-64 shrink-0 flex-col bg-[#1D4734]">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-[#111613]/45 backdrop-blur-xs" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-72 max-w-[85vw] bg-[#1D4734] flex flex-col">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Crisp Light Paper Panel (framed inside the Forest Pine shell) */}
      <div className="flex-1 flex flex-col min-w-0 lg:py-3 lg:pr-3">
        <div className="flex-1 flex flex-col bg-[#F6F8F5] lg:rounded-[28px] overflow-hidden shadow-xl">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[#E2E8E0] bg-white/80 backdrop-blur-xs px-5 md:px-8 py-4">
            <div className="flex items-center gap-3">
              <button
                type="button"
                className="lg:hidden rounded-xl border border-[#CFD7CE] bg-white p-2 text-[#111613]"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <div className="font-display text-lg font-semibold text-[#111613]">
                  Hello, <span className="font-bold">{firstName}</span>
                </div>
                <p className="text-xs text-[#58635B]">
                  {user?.department
                    ? `${user.department} · ${user.branch}`
                    : 'Here is your quantum-safe banking overview'}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <Badge tone="emerald">
                <ShieldCheck className="h-3.5 w-3.5" />
                ML-KEM-768 · ML-DSA-65 · AES-256-GCM
              </Badge>
              <Button variant="secondary" className="py-1.5 px-3 text-xs lg:hidden" onClick={handleLogout}>
                Sign Out
              </Button>
            </div>
          </header>

          <main className="flex-1 p-5 md:p-8 max-w-7xl w-full mx-auto">{children}</main>
        </div>
      </div>
    </div>
  );
};
