import React from 'react';
import { Loader2, ShieldAlert, CheckCircle2, AlertTriangle, Info } from 'lucide-react';

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div
    className={`rounded-xl border border-slate-800/80 bg-slate-900/80 backdrop-blur-sm shadow-lg shadow-slate-950/50 ${className}`}
  >
    {children}
  </div>
);

export const CardHeader: React.FC<{
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ title, subtitle, action }) => (
  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 px-5 py-4">
    <div>
      <h3 className="text-base font-semibold tracking-tight text-slate-100">{title}</h3>
      {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
    </div>
    {action && <div>{action}</div>}
  </div>
);

type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost' | 'emerald';

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: ButtonVariant;
    loading?: boolean;
  }
> = ({ variant = 'primary', loading = false, className = '', children, disabled, ...rest }) => {
  const styles: Record<ButtonVariant, string> = {
    primary: 'bg-blue-600 hover:bg-blue-500 text-white border border-blue-500/40',
    secondary: 'bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700',
    danger: 'bg-rose-600/90 hover:bg-rose-500 text-white border border-rose-500/40',
    emerald: 'bg-emerald-600 hover:bg-emerald-500 text-white border border-emerald-500/40',
    ghost: 'bg-transparent hover:bg-slate-800/70 text-slate-300 border border-transparent',
  };

  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer ${styles[variant]} ${className}`}
      {...rest}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
};

type BadgeTone = 'slate' | 'blue' | 'emerald' | 'amber' | 'rose';

export const Badge: React.FC<{
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
}> = ({ children, tone = 'slate', className = '' }) => {
  const tones: Record<BadgeTone, string> = {
    slate: 'bg-slate-800 text-slate-300 border-slate-700',
    blue: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
    emerald: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    amber: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    rose: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${tones[tone]} ${className}`}
    >
      {children}
    </span>
  );
};

export const AlertBanner: React.FC<{
  tone: 'success' | 'error' | 'warning' | 'info';
  title?: string;
  message: string;
}> = ({ tone, title, message }) => {
  const config = {
    success: {
      classes: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200',
      icon: <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />,
    },
    error: {
      classes: 'border-rose-500/40 bg-rose-500/10 text-rose-200',
      icon: <ShieldAlert className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />,
    },
    warning: {
      classes: 'border-amber-500/40 bg-amber-500/10 text-amber-200',
      icon: <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />,
    },
    info: {
      classes: 'border-blue-500/30 bg-blue-500/10 text-blue-200',
      icon: <Info className="h-4 w-4 text-blue-400 shrink-0 mt-0.5" />,
    },
  }[tone];

  return (
    <div className={`flex items-start gap-3 rounded-lg border px-4 py-3 text-sm ${config.classes}`}>
      {config.icon}
      <div>
        {title && <div className="font-semibold">{title}</div>}
        <div className="text-xs leading-relaxed opacity-95">{message}</div>
      </div>
    </div>
  );
};

export const Spinner: React.FC<{ label?: string }> = ({ label = 'Loading...' }) => (
  <div className="flex items-center justify-center gap-2.5 py-10 text-sm text-slate-400">
    <Loader2 className="h-5 w-5 animate-spin text-blue-400" />
    <span>{label}</span>
  </div>
);

export const EmptyState: React.FC<{
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 px-6 py-10 text-center">
    {icon && <div className="mb-3 text-slate-500">{icon}</div>}
    <h4 className="text-sm font-semibold text-slate-200">{title}</h4>
    <p className="mt-1 max-w-sm text-xs text-slate-400">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);
