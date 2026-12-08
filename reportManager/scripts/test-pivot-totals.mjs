// v3.9.13 — a P&L pivot ends with Total Income, Total Expense and Net Profit / Loss
import assert from 'node:assert/strict';
import { pnlPivotTotals } from '../src/utils/pivotTotals.ts';

// the reported combo export (two of its columns), with no summary from the server
const dims = [{ name: '7790 / 77042' }, { name: '2092 / 99999' }];
const L = (root_type, total, a, b) => ({ is_group: 0, root_type, total, by_dim: { '7790 / 77042': a, '2092 / 99999': b } });
const res = {
  dimensions: dims,
  accounts: [
    { is_group: 1, root_type: 'Income', total: 6985070.83, by_dim: {} },          // group rows are not added again
    L('Income', 6809495.6, 19812689.35, 0), L('Income', 184762.99, 0, 184762.99), L('Income', -9187.76, 0, 0),
    { is_group: 1, root_type: 'Expense', total: 16279266.44, by_dim: {} },
    L('Expense', 5230939.02, 9785483.11, 0), L('Expense', 11048327.42, 0, 7977555.94),
  ],
};
const [inc, exp, net] = pnlPivotTotals(res);
assert.equal(inc.label, 'Total Income');
assert.ok(Math.abs(inc.total - 6985070.83) < 0.005);
assert.ok(Math.abs(exp.total - 16279266.44) < 0.005);
assert.equal(net.label, 'Net Loss');
assert.ok(Math.abs(net.total - -9294195.61) < 0.005);                 // Income − Expense, not their sum
assert.ok(Math.abs(net.by_dim['7790 / 77042'] - 10027206.24) < 0.005);
assert.ok(Math.abs(net.by_dim['2092 / 99999'] - -7792792.95) < 0.005);
assert.equal(net.net, true);

// the server's summary wins (the figures the screen shows)
const withSummary = pnlPivotTotals({ ...res, summary: {
  total: { total_income: 10, total_expense: 4, net_profit: 6 },
  by_dim: { '7790 / 77042': { total_income: 7, total_expense: 1, net_profit: 6 } } } });
assert.deepEqual(withSummary.map((r) => [r.label, r.total]), [['Total Income', 10], ['Total Expense', 4], ['Net Profit', 6]]);
assert.equal(withSummary[2].by_dim['7790 / 77042'], 6);
console.log('pivot totals: passed');
