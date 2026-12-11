import React from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import type { RoleName } from '../types';
import { PortalLayout } from '../components/layout/PortalLayout';
import { Spinner } from '../components/ui/primitives';
import { LandingPage } from '../features/dashboard/LandingPage';
import { Login } from '../features/auth/Login';
import { Register } from '../features/auth/Register';
import { ForgotPassword } from '../features/auth/ForgotPassword';
import { CustomerDashboard } from '../features/dashboard/CustomerDashboard';
import { AccountsPage } from '../features/accounts/AccountsPage';
import { TransfersPage } from '../features/transfers/TransfersPage';
import { TransactionsPage } from '../features/transactions/TransactionsPage';
import { BeneficiariesPage } from '../features/beneficiaries/BeneficiariesPage';
import { StatementsPage } from '../features/statements/StatementsPage';
import { ProfilePage } from '../features/profile/ProfilePage';
import { CustomerSecurityPage } from '../features/security/CustomerSecurityPage';
import { EmployeeDashboardPage } from '../features/employees/EmployeeDashboardPage';
import { EmployeeDirectoryPage } from '../features/employees/EmployeeDirectoryPage';
import { TreasuryPage } from '../features/employees/TreasuryPage';
import { EmployeeMessagesPage } from '../features/messaging/EmployeeMessagesPage';
import { AuditorDashboardPage } from '../features/auditor/AuditorDashboardPage';
import { AuditorEventsPage } from '../features/auditor/AuditorEventsPage';
import { AuditLogsPage } from '../features/auditor/AuditLogsPage';
import { AttackSimulatorPage } from '../features/attack-simulator/AttackSimulatorPage';
import { LiveInterceptorPage } from '../features/attack-simulator/LiveInterceptorPage';
import { QuantumEstimatorPage } from '../features/pqc/QuantumEstimatorPage';
import { QKDHybridLabPage } from '../features/pqc/QKDHybridLabPage';
import { PQCStatusPage } from '../features/pqc/PQCStatusPage';

const ProtectedRoute: React.FC<{
  allowedRoles?: RoleName[];
  children: React.ReactNode;
}> = ({ allowedRoles, children }) => {
  const { isAuthenticated, loading, hasRole } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <Spinner label="Verifying authenticated session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !hasRole(...allowedRoles)) {
    return <Navigate to="/" replace />;
  }

  return <PortalLayout>{children}</PortalLayout>;
};

const EMPLOYEE_ROLES: RoleName[] = [
  'BRANCH_TELLER',
  'INTERBANK_TREASURY_OFFICER',
  'SECURITY_AUDITOR',
  'ADMIN',
];

const AUDITOR_ROLES: RoleName[] = ['SECURITY_AUDITOR', 'ADMIN'];

export const AppRouter: React.FC = () => {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />

      {/* Customer Banking Routes */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute allowedRoles={['CUSTOMER', 'ADMIN']}>
            <CustomerDashboard />
          </ProtectedRoute>
        }
      />
      <Route
        path="/accounts"
        element={
          <ProtectedRoute allowedRoles={['CUSTOMER', 'ADMIN']}>
            <AccountsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/transfers"
        element={
          <ProtectedRoute allowedRoles={['CUSTOMER', 'ADMIN']}>
            <TransfersPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/transactions"
        element={
          <ProtectedRoute allowedRoles={['CUSTOMER', 'ADMIN']}>
            <TransactionsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/beneficiaries"
        element={
          <ProtectedRoute allowedRoles={['CUSTOMER', 'ADMIN']}>
            <BeneficiariesPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/statements"
        element={
          <ProtectedRoute allowedRoles={['CUSTOMER', 'ADMIN']}>
            <StatementsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedRoute>
            <ProfilePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/security"
        element={
          <ProtectedRoute>
            <CustomerSecurityPage />
          </ProtectedRoute>
        }
      />

      {/* Employee Portal Routes */}
      <Route
        path="/employee/dashboard"
        element={
          <ProtectedRoute allowedRoles={EMPLOYEE_ROLES}>
            <EmployeeDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/employee/directory"
        element={
          <ProtectedRoute allowedRoles={EMPLOYEE_ROLES}>
            <EmployeeDirectoryPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/employee/messages"
        element={
          <ProtectedRoute allowedRoles={EMPLOYEE_ROLES}>
            <EmployeeMessagesPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/employee/treasury"
        element={
          <ProtectedRoute allowedRoles={['INTERBANK_TREASURY_OFFICER', 'ADMIN']}>
            <TreasuryPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/employee/security"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <AuditorEventsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/employee/audit"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <AuditLogsPage />
          </ProtectedRoute>
        }
      />

      {/* Security Auditor Console Routes */}
      <Route
        path="/auditor/dashboard"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <AuditorDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/auditor/events"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <AuditorEventsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/auditor/packets"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <AttackSimulatorPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/auditor/live-interceptor"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <LiveInterceptorPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/auditor/quantum-estimator"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <QuantumEstimatorPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/auditor/qkd-hybrid"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <QKDHybridLabPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/auditor/cryptographic-status"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <PQCStatusPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/auditor/audit-logs"
        element={
          <ProtectedRoute allowedRoles={AUDITOR_ROLES}>
            <AuditLogsPage />
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};
