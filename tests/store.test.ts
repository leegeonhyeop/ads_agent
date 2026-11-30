import { describe, it, expect } from 'vitest';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { JsonFileStore } from '@/lib/ad-agent/store';
import { makeAd } from './fixtures';

describe('JsonFileStore', () => {
  const file = () => path.join(mkdtempSync(path.join(tmpdir(), 'ads-')), 'nested', 'ads.json');

  it('returns [] when the file does not exist', async () => {
    expect(await new JsonFileStore(file()).list()).toEqual([]);
  });

  it('round-trips save, list, get, remove', async () => {
    const store = new JsonFileStore(file());
    const a = makeAd({ id: 'a' });
    await store.save(a);
    await store.save(makeAd({ id: 'b' }));
    await store.save({ ...a, headline: '바뀐 문구' });
    expect((await store.list()).map((x) => x.id)).toEqual(['a', 'b']);
    expect((await store.get('a'))?.headline).toBe('바뀐 문구');
    expect(await store.remove('a')).toBe(true);
    expect(await store.remove('a')).toBe(false);
    expect(await store.get('a')).toBeNull();
  });
});
