/* v3.9.13 — the bottom lines of a P&L pivot (by dimension, or a combination):
 * Total Income, Total Expense and Net Profit / Net Loss = Income − Expense —
 * never one "Total" that adds income and expenses together. Uses the server's
 * summary (the figures the screen shows); without one, the leaf accounts by
 * root type. Pure. */
export interface PivotTotalsRow {
  is_group?: number | boolean; root_type?: string; by_dim?: Record<string, number>; total?: number;
}
export interface PivotTotalsInput {
  accounts: PivotTotalsRow[];
  dimensions: { name: string }[];
  summary?: {
    total?: { total_income?: number; total_expense?: number; net_profit?: number };
    by_dim?: Record<string, { total_income?: number; total_expense?: number; net_profit?: number }>;
  };
}

export function pnlPivotTotals(result: PivotTotalsInput): { label: string; total: number; by_dim: Record<string, number>; net?: boolean }[] {
  const dims = result.dimensions || [];
  const leaves = (result.accounts || []).filter((a) => !a.is_group);
  const sum = (rows: PivotTotalsRow[], dim?: string) =>
    rows.reduce((s, a) => s + (dim ? (a.by_dim?.[dim] || 0) : (a.total || 0)), 0);
  const inc = leaves.filter((a) => a.root_type === 'Income');
  const exp = leaves.filter((a) => a.root_type === 'Expense');
  const sm = result.summary;
  const pick = (k: 'total_income' | 'total_expense', rows: PivotTotalsRow[]) => {
    const by: Record<string, number> = {};
    for (const d of dims) by[d.name] = sm?.by_dim?.[d.name]?.[k] ?? sum(rows, d.name);
    return { total: sm?.total?.[k] ?? sum(rows), by_dim: by };
  };
  const i = pick('total_income', inc);
  const e = pick('total_expense', exp);
  const nb: Record<string, number> = {};
  for (const d of dims) nb[d.name] = sm?.by_dim?.[d.name]?.net_profit ?? (i.by_dim[d.name] - e.by_dim[d.name]);
  const net = sm?.total?.net_profit ?? (i.total - e.total);
  return [
    { label: 'Total Income', ...i },
    { label: 'Total Expense', ...e },
    { label: net < 0 ? 'Net Loss' : 'Net Profit', total: net, by_dim: nb, net: true },
  ];
}
