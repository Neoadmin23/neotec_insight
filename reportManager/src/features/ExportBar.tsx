import { useEffect, useState } from 'react';
import { presentationNote } from './CurrencySelect';
import { t } from '../utils/i18n';
import BrandKitModal from './shell/BrandKitModal';
import { csvDoc, imageDoc, pdfDoc, printDoc, xlsxDoc, type ReportDoc } from '../utils/reportdoc';
import { frameParts, loadPrint, savePrint, toLayout, type ReportPrintSettings } from '../utils/printSettings';
import { fetchLetterhead, type LetterheadPayload } from '../utils/letterhead';
import { PrintLayoutModal } from './PrintLayoutModal';
import { applyColumnPick, loadHidden, saveHidden } from '../utils/columnPick';

/* v2.55.0 — the same output row on every report menu.
 *
 * Before this, what you could do with a report depended on which report it
 * was: the ledger had Excel/Print/PDF, the statements had Excel/Print, the
 * pivots had CSV, and nothing had an image. Each toolbar was hand-rolled next
 * to the Run button, so adding a format meant editing every screen and
 * inevitably missing one.
 *
 * A screen now hands over a `getDoc()` and gets all five formats plus the
 * print setup. `getDoc` is a callback rather than a value because building the
 * document for a large ledger is not free — it runs when a button is pressed,
 * not on every render.
 */

interface Props {
  /** Build the document to export. Return null when there's nothing to send. */
  getDoc: () => ReportDoc | null;
  /** v3.4.0 — key for this report's own layout + letterhead (e.g. 'general_ledger') */
  reportKey?: string;
  reportLabel?: string;
  /** Company docname — selects which Brand Kit the gear edits. */
  company?: string;
  companyLabel?: string;
  /** Disable every output (typically: the report hasn't been run yet). */
  disabled?: boolean;
  /** Hide individual formats where they genuinely don't apply. */
  omit?: Array<'xlsx' | 'csv' | 'pdf' | 'print' | 'image'>;
  /** Extra buttons rendered before the outputs (Run, Fields, …). */
  children?: React.ReactNode;
  /** v3.9.13 — the result's presentation-currency info; named on every export */
  presentation?: any;
}

type Job = '' | 'pdf' | 'image' | 'xlsx';

export function ExportBar({ getDoc: getDocRaw, company, companyLabel, disabled, omit = [], children, reportKey, reportLabel, presentation }: Props) {
  // v3.9.13 — every export says which currency (and rate) its figures are in
  const getDoc = (): ReportDoc | null => {
    const d = getDocRaw();
    const note = presentationNote(presentation);
    if (!d || !note || (d.subtitle || '').includes(note)) return d;
    return { ...d, subtitle: d.subtitle ? `${d.subtitle} · ${note}` : note };
  };
  // v3.4.0 — per-report layout and letterhead
  const key = reportKey || 'report';
  const [layoutOpen, setLayoutOpen] = useState(false);
  // v3.7.5 — columns to include in the exports
  const [hiddenCols, setHiddenCols] = useState<string[]>(() => loadHidden(reportKey || 'report'));
  const [colsOpen, setColsOpen] = useState<string[] | null>(null);
  const [ps, setPs] = useState<ReportPrintSettings>(() => loadPrint(key, company));
  const [lh, setLh] = useState<LetterheadPayload | null>(null);
  useEffect(() => { setPs(loadPrint(key, company)); }, [key, company]);
  useEffect(() => {
    let live = true;
    if (!ps.letterhead) { setLh(null); return; }
    fetchLetterhead(ps.letterhead, company || undefined).then((p) => { if (live) setLh(p); }).catch(() => { if (live) setLh(null); });
    return () => { live = false; };
  }, [ps.letterhead, company]);
  const [busy, setBusy] = useState<Job>('');
  const [setupOpen, setSetupOpen] = useState(false);
  const [err, setErr] = useState('');

  const show = (k: 'xlsx' | 'csv' | 'pdf' | 'print' | 'image') => !omit.includes(k);

  /** One guard for all five: resolve the document, surface a failure inline
   *  rather than in an alert, and never leave a button stuck in "…". */
  const run = async (job: Job, fn: (doc: ReportDoc) => void | Promise<void>) => {
    if (busy) return;
    setErr('');
    let doc: ReportDoc | null = null;
    try { doc = getDoc(); } catch (e: any) { setErr(e?.message || t('Could not build the export.')); return; }
    if (!doc) { setErr(t('Run the report first.')); return; }
    doc = applyColumnPick(doc, hiddenCols);
    doc = { ...doc, layout: { ...(doc.layout || {}), ...toLayout(ps) }, letterhead: lh || doc.letterhead || null,
      frame: frameParts(ps, lh) };
    if (job) setBusy(job);
    try {
      await fn(doc);
    } catch (e: any) {
      setErr(e?.message || t('Export failed.'));
    } finally {
      if (job) setBusy('');
    }
  };

  return (
    <div className="ni-exportbar">
      {children}
      {show('xlsx') && (
        <button type="button" disabled={disabled || busy === 'xlsx'} title={t('Download as an Excel workbook')}
          onClick={() => run('xlsx', xlsxDoc)}>{busy === 'xlsx' ? t('Building…') : t('Excel')}</button>
      )}
      {show('csv') && (
        <button type="button" disabled={disabled} title={t('Download as CSV')}
          onClick={() => run('', csvDoc)}>{t('CSV')}</button>
      )}
      {show('pdf') && (
        <button type="button" disabled={disabled || busy === 'pdf'} title={t('Render a PDF on the server')}
          onClick={() => run('pdf', pdfDoc)}>{busy === 'pdf' ? t('Rendering…') : t('PDF')}</button>
      )}
      {show('print') && (
        <button type="button" disabled={disabled} title={t('Open the print dialog')}
          onClick={() => run('', printDoc)}>{t('Print')}</button>
      )}
      {show('image') && (
        <button type="button" disabled={disabled || busy === 'image'} title={t('Download as a PNG image')}
          onClick={() => run('image', imageDoc)}>{busy === 'image' ? t('Capturing…') : t('Image')}</button>
      )}
      <button type="button" className="ni-exp-gear" title={t('Choose the columns to print and export')} disabled={disabled}
        onClick={() => {
          try { const d = getDoc(); if (d) setColsOpen(d.columns.slice(1).map((c) => c.label)); else setErr(t('Run the report first.')); }
          catch (e: any) { setErr(e?.message || t('Could not build the export.')); }
        }}>
        <span aria-hidden>☰</span>
        <span className="ni-exp-gear-lbl">{t('Columns')}{hiddenCols.length ? ` · ${hiddenCols.length} ${t('hidden')}` : ''}</span>
      </button>
      {colsOpen && (
        <div className="theme-overlay" onClick={(e) => { if (e.target === e.currentTarget) setColsOpen(null); }}>
          <div className="theme-panel" role="dialog" aria-label={t('Columns to export')} style={{ width: 'min(420px, 100%)' }}>
            <div className="theme-h"><h3>{t('Columns to Print and Export')}</h3>
              <button type="button" className="cp-x" onClick={() => setColsOpen(null)}>×</button></div>
            <p className="bk-hint">{t('Applies to Print, PDF, Excel, CSV and Image for this report. The first column always stays.')}</p>
            {colsOpen.map((l) => (
              <label key={l} style={{ display: 'flex', gap: 8, alignItems: 'center', padding: '4px 0' }}>
                <input type="checkbox" checked={!hiddenCols.includes(l)}
                  onChange={(e) => {
                    const next = e.target.checked ? hiddenCols.filter((x) => x !== l) : [...hiddenCols, l];
                    setHiddenCols(next); saveHidden(key, next);
                  }} />
                {t(l)}
              </label>
            ))}
            <div className="pl-actions">
              <button type="button" className="bk-btn" onClick={() => { setHiddenCols([]); saveHidden(key, []); }}>{t('Show All')}</button>
              <button type="button" className="bk-btn bk-primary" onClick={() => setColsOpen(null)}>{t('Done')}</button>
            </div>
          </div>
        </div>
      )}
      <button type="button" className="ni-exp-gear" title={t('This report: letterhead, field positions, paper, sizes')}
        onClick={() => setLayoutOpen(true)}>
        <span aria-hidden>▤</span>
        <span className="ni-exp-gear-lbl">{t('Layout')}{ps.letterhead ? ` · ${ps.letterhead}` : ''}</span>
      </button>
      {layoutOpen && (
        <PrintLayoutModal reportLabel={reportLabel || key} value={ps}
          onSave={(v) => { setPs(v); savePrint(key, company, v); }} onClose={() => setLayoutOpen(false)} />
      )}
      <button type="button" className="ni-exp-gear" title={t('Print setup — letterhead, logo, borders, paper')}
        onClick={() => setSetupOpen(true)}>
        <span aria-hidden>⚙</span>
        <span className="ni-exp-gear-lbl">{t('Setup')}</span>
      </button>
      {err && <span className="ni-exp-err" role="status">{err}</span>}
      {setupOpen && (
        <BrandKitModal company={company} companyLabel={companyLabel}
          onClose={() => setSetupOpen(false)} />
      )}
    </div>
  );
}

export default ExportBar;
