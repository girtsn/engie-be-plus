import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
globalThis.HTMLElement=class {};
globalThis.customElements={get:()=>null,define:()=>{}};
const src=await readFile(new URL('../custom_components/engie_be_plus/www/managed-panel.js',import.meta.url),'utf8');
// Import using a data URL with a fixed version instead of file URL in this offline harness.
const {period}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
test('inclusive calendar month',()=>assert.deepEqual(period('month','2026-03-08'),{start:'2026-03-01',end:'2026-03-08'}));
test('previous month leap day',()=>assert.deepEqual(period('month','2024-03-08',-1),{start:'2024-02-01',end:'2024-02-29'}));
test('seven days',()=>assert.deepEqual(period('7d','2026-03-08'),{start:'2026-03-02',end:'2026-03-08'}));
test('future month rejected',()=>assert.throws(()=>period('month','2026-03-08',1)));
