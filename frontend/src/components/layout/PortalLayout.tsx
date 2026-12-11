import React from 'react';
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
  MessageSquareLock,
  Radar,
  Radio,
  ShieldAlert,
  ShieldCheck,
  UserCircle,
  Users,
  Wallet,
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

  const isCustomer = hasRole('CUSTOMER');
  const isEmployee = hasRole(
    'BRANCH_TELLER',
    'INTERBANK_TREASURY_OFFICER',
    'SECURITY_AUDITOR',
    'ADMIN',
  );
  const isAuditorOrAdmin = hasRole('SECURITY_AUDITOR', 'ADMIN');

  const customerNav: NavItem[] = [
    { to: '/dashboard', label: 'Dashboard', icon: <LayoutDashboard className="h-4 w-4" /> },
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
    { to: '/employee/messages', label: 'Encrypted Messaging', icon: <MessageSquareLock className="h-4 w-4" /> },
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

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      {/* Sidebar */}
      <aside className="hidden lg:flex w-68 flex-col border-r border-slate-800/80 bg-slate-900/60">
        <div className="flex items-center gap-2.5 border-b border-slate-800/80 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600/20 border border-blue-500/30 text-blue-400">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <Link to="/" className="text-base font-bold tracking-tight text-white">
              Q-Vault
            </Link>
            <div className="text-[11px] font-medium text-blue-400">Phase 1 · NIST PQC</div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
          {isCustomer && (
            <div>
              <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Customer Banking
              </div>
              <nav className="space-y-1">
                {customerNav.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-blue-600/15 text-blue-300 border border-blue-500/30'
                          : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-100'
                      }`
                    }
                  >
                    {item.icon}
                    {item.label}
                  </NavLink>
                ))}
              </nav>
            </div>
          )}

          {isEmployee && (
            <div>
              <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Employee Operations
              </div>
              <nav className="space-y-1">
                {employeeNav.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-blue-600/15 text-blue-300 border border-blue-500/30'
                          : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-100'
                      }`
                    }
                  >
                    {item.icon}
                    {item.label}
                  </NavLink>
                ))}
              </nav>
            </div>
          )}

          {isAuditorOrAdmin && (
            <div>
              <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Security Auditor Console
              </div>
              <nav className="space-y-1">
                {auditorNav.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-blue-600/15 text-blue-300 border border-blue-500/30'
                          : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-100'
                      }`
                    }
                  >
                    {item.icon}
                    {item.label}
                  </NavLink>
                ))}
              </nav>
            </div>
          )}
        </div>

        <div className="border-t border-slate-800/80 p-4">
          <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-3">
            <div className="text-xs font-semibold text-slate-200 truncate">{user?.full_name}</div>
            <div className="text-[11px] text-slate-400 truncate">{user?.email}</div>
            <div className="mt-2 flex flex-wrap gap-1">
              {user?.roles.map((r) => (
                <Badge key={r} tone="blue">
                  {r}
                </Badge>
              ))}
            </div>
          </div>
          <Button variant="ghost" className="mt-2 w-full justify-start text-rose-300 hover:text-rose-200" onClick={handleLogout}>
            <LogOut className="h-4 w-4" />
            Sign Out
          </Button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 bg-slate-900/40 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <span className="lg:hidden font-bold text-white">Q-Vault</span>
            <Badge tone="emerald">
              <ShieldCheck className="h-3.5 w-3.5" />
              ML-KEM-768 + ML-DSA-65 + AES-256-GCM
            </Badge>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden sm:inline text-xs text-slate-400">
              {user?.department ? `${user.department} · ${user.branch}` : 'Retail Digital Banking'}
            </span>
            <Button variant="secondary" className="lg:hidden py-1.5 px-3 text-xs" onClick={handleLogout}>
              Sign Out
            </Button>
          </div>
        </header>

        <main className="flex-1 p-5 md:p-7 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
