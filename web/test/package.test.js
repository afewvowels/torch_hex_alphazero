import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

test('web/package.json is a private ES module package with no dependencies', async () => {
  const url = new URL('../package.json', import.meta.url);
  const pkg = JSON.parse(await readFile(url, 'utf8'));
  assert.deepEqual(pkg, { private: true, type: 'module' });
});
