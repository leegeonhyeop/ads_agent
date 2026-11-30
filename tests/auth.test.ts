import { describe, it, expect, afterEach } from 'vitest';
import { isAdmin } from '@/lib/ad-agent/auth';
import { isValidPhotoName } from '@/lib/ad-agent/photo-name';

const req = (pw?: string) => new Request('http://x', { headers: pw === undefined ? {} : { 'x-admin-password': pw } });

describe('isAdmin', () => {
  const original = process.env.ADMIN_PASSWORD;
  afterEach(() => {
    process.env.ADMIN_PASSWORD = original;
  });

  it('accepts the right password', () => {
    process.env.ADMIN_PASSWORD = 'secret1';
    expect(isAdmin(req('secret1'))).toBe(true);
  });
  it('rejects a wrong password of the same length', () => {
    process.env.ADMIN_PASSWORD = 'secret1';
    expect(isAdmin(req('secret2'))).toBe(false);
  });
  it('rejects a password of different length', () => {
    process.env.ADMIN_PASSWORD = 'secret1';
    expect(isAdmin(req('secret12'))).toBe(false);
  });
  it('rejects a missing header', () => {
    process.env.ADMIN_PASSWORD = 'secret1';
    expect(isAdmin(req())).toBe(false);
  });
  it('rejects everyone when ADMIN_PASSWORD is not set', () => {
    delete process.env.ADMIN_PASSWORD;
    expect(isAdmin(req(''))).toBe(false);
  });
});

describe('isValidPhotoName', () => {
  it.each([
    ['places/ChIJ_a-b/photos/AbC_12-x', true],
    ['../x', false],
    ['https://evil.example/a', false],
    ['places/a/photos/b?x=1', false],
    ['places/a/photos/b/../../c', false],
    ['', false],
  ])('%s → %s', (name, ok) => {
    expect(isValidPhotoName(name)).toBe(ok);
  });
});

import { isKnownPhoto } from '@/lib/ad-agent/photo-name';
import { makeAd } from './fixtures';

describe('isKnownPhoto', () => {
  const cards = [makeAd()];
  it('allows a stored candidate photo', () => {
    expect(isKnownPhoto('places/p/photos/b', cards)).toBe(true);
  });
  it('rejects a valid-looking photo no ad uses', () => {
    expect(isKnownPhoto('places/other/photos/z', cards)).toBe(false);
  });
});
