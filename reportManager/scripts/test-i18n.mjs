// v3.9.14 — labels changed to Title Case keep their Arabic: the lookup ignores case
import assert from 'node:assert/strict';
import { setLangGlobal, t } from '../src/utils/i18n.ts';
globalThis.document = undefined;
setLangGlobal('ar');
assert.equal(t('Expand All'), t('Expand all'));
assert.notEqual(t('Expand All'), 'Expand All');
assert.equal(t('Fiscal Year'), t('Fiscal year'));
assert.equal(t('Something Not In The Dictionary'), 'Something Not In The Dictionary');
setLangGlobal('en');
assert.equal(t('Expand All'), 'Expand All');
console.log('i18n: passed');
