import React from 'react';
import { Loader2, ShieldAlert, CheckCircle2, AlertTriangle, Info } from 'lucide-react';

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div
    className={`rounded-2xl border border-[#D5DDD3] bg-white shadow-[0_1px_2px_rgba(17,22,19,0.04)] ${className}`}
  >
    {children}
  </div>
);

export const CardHeader: React.FC<{
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ title, subtitle, action }) => (
  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5EAE3] px-5 py-4">
    <div>
      <h3 className="font-display text-base font-semibold tracking-tight text-[#111613]">{title}</h3>
      {subtitle && <p className="mt-0.5 text-xs text-[#58635B]">{subtitle}</p>}
    </div>
    {action && <div>{action}</div>}
  </div>
);

export type StatTileTone = 'sand' | 'rose' | 'copper' | 'teal' | 'sage' | 'pine';

export const StatTile: React.FC<{
  label: string;
  value: string | number;
  tag?: string;
  sublabel?: string;
  tone?: StatTileTone;
  icon: React.ReactNode;
}> = ({ label, value, tag, sublabel, tone = 'sand', icon }) => {
  const palette: Record<StatTileTone, string> = {
    sand: 'bg-[#D4C4BA] text-[#111613]',
    rose: 'bg-[#CAA9A3] text-[#111613]',
    copper: 'bg-[#E09B6B] text-[#111613]',
    teal: 'bg-[#849FA8] text-[#111613]',
    sage: 'bg-[#E4E8E3] text-[#111613]',
    pine: 'bg-[#1D4734] text-white',
  };
  const isPine = tone === 'pine';

  return (
    <div className={`relative rounded-2xl p-5 transition-transform duration-150 hover:-translate-y-0.5 ${palette[tone]}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          {tag && (
            <span
              className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                isPine ? 'bg-white/15 text-white' : 'bg-white/85 text-[#111613]'
              }`}
            >
              {tag}
            </span>
          )}
          <p className={`mt-2.5 text-xs font-medium ${isPine ? 'text-white/75' : 'text-[#111613]/75'}`}>
            {label}
          </p>
        </div>
        <div
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ring-4 ${
            isPine
              ? 'bg-[#E09B6B] text-[#111613] ring-[#1D4734]'
              : 'bg-[#111613] text-white ring-[#F7F8F5]'
          }`}
        >
          {icon}
        </div>
      </div>
      <div className="mt-3 font-display text-2xl font-semibold tracking-tight break-words">{value}</div>
      {sublabel && (
        <p className={`mt-1 text-[11px] ${isPine ? 'text-white/70' : 'text-[#111613]/70'}`}>{sublabel}</p>
      )}
    </div>
  );
};

type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost' | 'emerald';

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: ButtonVariant;
    loading?: boolean;
  }
> = ({ variant = 'primary', loading = false, className = '', children, disabled, ...rest }) => {
  const styles: Record<ButtonVariant, string> = {
    primary: 'bg-[#1D4734] hover:bg-[#153627] text-white border border-[#1D4734]',
    secondary: 'bg-white hover:bg-[#EEF2ED] text-[#111613] border border-[#CFD7CE]',
    danger: 'bg-[#B91C1C] hover:bg-[#991B1B] text-white border border-[#B91C1C]',
    emerald: 'bg-[#E09B6B] hover:bg-[#D48A56] text-[#111613] border border-[#D48A56] font-semibold',
    ghost: 'bg-transparent hover:bg-[#E4E8E3]/70 text-[#2E3831] border border-transparent',
  };

  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer ${styles[variant]} ${className}`}
      {...rest}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
};

export type BadgeTone = 'slate' | 'blue' | 'emerald' | 'amber' | 'rose';

export const Badge: React.FC<{
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
}> = ({ children, tone = 'slate', className = '' }) => {
  const tones: Record<BadgeTone, string> = {
    slate: 'bg-[#E4E8E3] text-[#2F3A33] border-[#CFD7CE]',
    blue: 'bg-[#849FA8]/25 text-[#1F3A44] border-[#849FA8]/50',
    emerald: 'bg-[#1D4734]/12 text-[#1D4734] border-[#1D4734]/25',
    amber: 'bg-[#E09B6B]/28 text-[#6E3610] border-[#E09B6B]/60',
    rose: 'bg-[#FEE2E2] text-[#991B1B] border-[#FECACA]',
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
      classes: 'border-[#1D4734]/30 bg-[#1D4734]/8 text-[#143325]',
      icon: <CheckCircle2 className="h-4 w-4 text-[#1D4734] shrink-0 mt-0.5" />,
    },
    error: {
      classes: 'border-[#FCA5A5] bg-[#FEF2F2] text-[#7F1D1D]',
      icon: <ShieldAlert className="h-4 w-4 text-[#B91C1C] shrink-0 mt-0.5" />,
    },
    warning: {
      classes: 'border-[#E09B6B]/70 bg-[#FDF3EC] text-[#6E3610]',
      icon: <AlertTriangle className="h-4 w-4 text-[#B45309] shrink-0 mt-0.5" />,
    },
    info: {
      classes: 'border-[#849FA8]/55 bg-[#EEF3F5] text-[#1E3640]',
      icon: <Info className="h-4 w-4 text-[#375966] shrink-0 mt-0.5" />,
    },
  }[tone];

  return (
    <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${config.classes}`}>
      {config.icon}
      <div className="min-w-0">
        {title && <div className="font-semibold">{title}</div>}
        <div className="text-xs leading-relaxed opacity-95">{message}</div>
      </div>
    </div>
  );
};

export const Spinner: React.FC<{ label?: string }> = ({ label = 'Loading...' }) => (
  <div className="flex items-center justify-center gap-2.5 py-12 text-sm text-[#58635B]">
    <Loader2 className="h-5 w-5 animate-spin text-[#1D4734]" />
    <span>{label}</span>
  </div>
);

export const EmptyState: React.FC<{
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#C7D1C5] bg-[#F7F8F5] px-6 py-10 text-center">
    {icon && <div className="mb-3 text-[#6E7A71]">{icon}</div>}
    <h4 className="font-display text-sm font-semibold text-[#111613]">{title}</h4>
    <p className="mt-1 max-w-sm text-xs text-[#58635B]">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);
