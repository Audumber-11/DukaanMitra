import type { Lang } from "./types";

const LOCALES: Record<Lang, string> = {
  mr: "mr-IN",
  hi: "hi-IN",
  en: "en-IN",
};

export function formatNumber(value: number | null | undefined, maxDigits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: maxDigits,
  }).format(value);
}

export function formatMoney(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const hasPaise = Math.abs(value - Math.round(value)) > 0.009;
  return `₹${new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: hasPaise ? 2 : 0,
    maximumFractionDigits: hasPaise ? 2 : 0,
  }).format(value)}`;
}

export function formatQty(value: number | null | undefined, unit?: string | null): string {
  if (value === null || value === undefined) return "—";
  const number = formatNumber(value, 3);
  return unit ? `${number} ${unit}` : number;
}

export function todayISO(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

export function monthISO(): string {
  return todayISO().slice(0, 7);
}

export function formatDate(iso: string | null | undefined, lang: Lang = "en"): string {
  if (!iso) return "—";
  const parsed = new Date(`${iso.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return iso;
  try {
    return new Intl.DateTimeFormat(LOCALES[lang], {
      day: "numeric",
      month: "short",
      year: "numeric",
    }).format(parsed);
  } catch {
    return iso;
  }
}

export function formatShortDate(iso: string, lang: Lang = "en"): string {
  const parsed = new Date(`${iso.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return iso;
  try {
    return new Intl.DateTimeFormat(LOCALES[lang], { day: "numeric", month: "short" }).format(parsed);
  } catch {
    return iso.slice(5);
  }
}

export function formatTime(isoTimestamp: string | null | undefined, lang: Lang = "en"): string {
  if (!isoTimestamp) return "";
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) return "";
  try {
    return new Intl.DateTimeFormat(LOCALES[lang], {
      hour: "2-digit",
      minute: "2-digit",
    }).format(parsed);
  } catch {
    return parsed.toTimeString().slice(0, 5);
  }
}

export function isToday(iso: string): boolean {
  return iso.slice(0, 10) === todayISO();
}

export function monthLabel(month: string, lang: Lang = "en"): string {
  const [year, monthNumber] = month.split("-").map(Number);
  if (!year || !monthNumber) return month;
  const parsed = new Date(year, monthNumber - 1, 1);
  try {
    return new Intl.DateTimeFormat(LOCALES[lang], { month: "long", year: "numeric" }).format(parsed);
  } catch {
    return month;
  }
}
