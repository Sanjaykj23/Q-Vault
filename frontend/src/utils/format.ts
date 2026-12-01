import { format } from 'date-fns';

export function formatINRFromPaise(paise: number): string {
  const negative = paise < 0;
  const rupees = Math.abs(paise) / 100;
  const formatted = rupees.toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return `${negative ? '-' : ''}₹${formatted}`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return format(new Date(iso), 'dd MMM yyyy, HH:mm');
  } catch {
    return iso;
  }
}

export function generateIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `qv-${crypto.randomUUID()}`;
  }
  return `qv-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

export function extractApiErrorMessage(err: unknown, fallback = 'An unexpected error occurred.'): string {
  if (typeof err === 'object' && err !== null && 'response' in err) {
    const resp = (err as { response?: { data?: { error?: { message?: string }; detail?: string } } }).response;
    const msg = resp?.data?.error?.message ?? resp?.data?.detail;
    if (typeof msg === 'string' && msg.trim().length > 0) {
      return msg;
    }
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}
