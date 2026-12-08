/* v3.9.13 — the presentation-currency choice, the same on every report.
 * Figures convert at one rate: the latest ERPNext Currency Exchange rate on or
 * before the report's end date. The server says which rate it used, or that it
 * found none (the figures then stay in the company's currency). */
import { useEffect, useState } from 'react';
import { api } from '../utils/api';
import { t } from '../utils/i18n';

type Cur = { name: string; currency_name?: string };
const cache = new Map<string, Promise<{ company_currency?: string; currencies?: Cur[] }>>();

function options(company: string) {
  if (!cache.has(company)) {
    cache.set(company, (api.listReportFilterOptions(company) as Promise<any>).catch(() => {
      cache.delete(company);
      return {};
    }));
  }
  return cache.get(company)!;
}

export function CurrencySelect({ company, value, onChange, label = true }: {
  company: string | null | undefined; value: string; onChange: (v: string) => void; label?: boolean;
}) {
  const [opts, setOpts] = useState<{ company_currency?: string; currencies?: Cur[] }>({});
  useEffect(() => {
    let live = true;
    if (company) options(company).then((o) => { if (live) setOpts(o || {}); });
    else setOpts({});
    return () => { live = false; };
  }, [company]);
  const sel = (
    <select value={value} onChange={(e) => onChange(e.target.value)} title={t('Presentation currency')}>
      <option value="">{opts.company_currency || t('Default')}</option>
      {(opts.currencies || []).filter((c) => c.name !== opts.company_currency).map((c) => (
        <option key={c.name} value={c.name}>{c.name}{c.currency_name ? ` — ${c.currency_name}` : ''}</option>
      ))}
    </select>
  );
  return label ? <label><span className="flbl">{t('Currency')}</span>{sel}</label> : sel;
}

/** What the server did: the rate used, or that no rate was found. */
export function presentationNote(p: any): string {
  if (!p) return '';
  if (p.rate_missing) {
    return `${t('No exchange rate')} ${p.company_currency} → ${p.requested_currency || p.presentation_currency || ''} ${t('on or before')} ${p.as_of_date}: ${t('figures are in')} ${p.company_currency}.`;
  }
  if (p.presentation_currency && p.company_currency && p.presentation_currency !== p.company_currency) {
    return `${t('In')} ${p.presentation_currency} @ ${Number(p.conversion_rate).toPrecision(6)} ${t('per')} ${p.company_currency} (${p.as_of_date}).`;
  }
  return '';
}

export function CurrencyNote({ p }: { p: any }) {
  const s = presentationNote(p);
  if (!s) return null;
  return <span className={'cur-note' + (p?.rate_missing ? ' cur-note-warn' : '')}
    style={{ fontSize: 11, color: p?.rate_missing ? '#854f0b' : 'var(--info, #0c447c)' }}>{p?.rate_missing ? '⚠ ' : ''}{s}</span>;
}
