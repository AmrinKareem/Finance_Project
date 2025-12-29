// src/utils/period.ts
const MONTHS_FULL = [
  "january", "february", "march", "april", "may", "june",
  "july", "august", "september", "october", "november", "december"
];

export function periodToLabel(cperiod: any): string {
  if (cperiod === null || cperiod === undefined) return "unknown-period";

  // If already looks like full label e.g. "january-2019"
  const s0 = String(cperiod).trim().toLowerCase();
  const m0 = s0.match(/^([a-z]+)[-_ ](\d{4})$/);
  if (m0 && MONTHS_FULL.includes(m0[1])) {
    return `${m0[1]}-${m0[2]}`;
  }

  // If given number-like, normalize to 6 digits YYYYMM
  const digits = String(cperiod).replace(/[^\d]/g, "");
  if (digits.length !== 6) return s0;

  const year = Number(digits.slice(0, 4));
  const month = Number(digits.slice(4, 6));
  if (!Number.isFinite(year) || month < 1 || month > 12) return s0;

  return `${MONTHS_FULL[month - 1]}-${year}`;
}
