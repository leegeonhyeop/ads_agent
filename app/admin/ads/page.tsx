'use client';

import { useCallback, useEffect, useState, type CSSProperties, type FormEvent } from 'react';
import { AdCard, photoUrl } from '@/components/ad-agent/AdCard';
import { HEADLINE_MAX, type AdCard as Ad } from '@/lib/ad-agent/types';

const PW_KEY = 'ad-agent-admin-password';
const len = (s: string) => [...s].length;

const btn = (primary = false): CSSProperties => ({
  padding: '8px 14px', borderRadius: 10, border: primary ? 'none' : '1px solid #ccc', cursor: 'pointer',
  background: primary ? '#ff7a00' : '#fff', color: primary ? '#fff' : '#222', fontWeight: 600, fontSize: 14,
});
const box: CSSProperties = { background: '#fff', borderRadius: 14, padding: 16, border: '1px solid #eee' };

export default function AdminAds() {
  const [password, setPassword] = useState('');
  const [authed, setAuthed] = useState(false);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ads, setAds] = useState<Ad[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [headline, setHeadline] = useState('');

  const api = useCallback(
    async (path: string, init: RequestInit = {}, pw = password) => {
      const res = await fetch(path, {
        ...init,
        headers: { 'content-type': 'application/json', 'x-admin-password': pw, ...(init.headers ?? {}) },
      });
      if (res.status === 204) return null;
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.error ?? `요청 실패 (${res.status})`);
      return body;
    },
    [password],
  );

  const load = useCallback(
    async (pw = password) => {
      const list = (await api('/api/ad-agent/ads?all=1', {}, pw)) as Ad[];
      setAds(list);
      return list;
    },
    [api, password],
  );

  const login = async (pw: string) => {
    try {
      setError(null);
      await load(pw);
      setPassword(pw);
      setAuthed(true);
      sessionStorage.setItem(PW_KEY, pw);
    } catch (e) {
      setError((e as Error).message);
      sessionStorage.removeItem(PW_KEY);
    }
  };

  useEffect(() => {
    const saved = sessionStorage.getItem(PW_KEY);
    if (saved) void login(saved);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selected = ads.find((a) => a.id === selectedId) ?? null;
  useEffect(() => setHeadline(selected?.headline ?? ''), [selected?.id, selected?.headline]);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const create = (e: FormEvent) => {
    e.preventDefault();
    void run(async () => {
      const card = (await api('/api/ad-agent/draft', { method: 'POST', body: JSON.stringify({ input }) })) as Ad;
      await load();
      setSelectedId(card.id);
      setInput('');
    });
  };

  const patch = (body: Partial<Pick<Ad, 'headline' | 'photoName' | 'status'>>) =>
    run(async () => {
      if (!selected) return;
      await api(`/api/ad-agent/ads/${selected.id}`, { method: 'PATCH', body: JSON.stringify(body) });
      await load();
    });

  const remove = () =>
    run(async () => {
      if (!selected || !confirm(`"${selected.name}" 광고를 삭제할까요? 되돌릴 수 없어요.`)) return;
      await api(`/api/ad-agent/ads/${selected.id}`, { method: 'DELETE' });
      setSelectedId(null);
      await load();
    });

  if (!authed) {
    return (
      <main style={{ maxWidth: 360, margin: '80px auto', padding: 16 }}>
        <h1 style={{ fontSize: 20 }}>광고 관리자</h1>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void login(password);
          }}
          style={{ display: 'grid', gap: 8 }}
        >
          <input type="password" placeholder="관리자 비밀번호" value={password} onChange={(e) => setPassword(e.target.value)}
            style={{ padding: 10, borderRadius: 10, border: '1px solid #ccc', fontSize: 15 }} />
          <button style={btn(true)}>들어가기</button>
        </form>
        {error && <p style={{ color: '#c00', fontSize: 13 }}>{error}</p>}
      </main>
    );
  }

  const headlineLen = len(headline.trim());

  return (
    <main style={{ maxWidth: 760, margin: '0 auto', padding: 16, display: 'grid', gap: 16 }}>
      <h1 style={{ fontSize: 20, margin: '8px 0 0' }}>광고 카드 만들기</h1>

      <form onSubmit={create} style={{ ...box, display: 'grid', gap: 8 }}>
        <label htmlFor="ad-input" style={{ fontSize: 14, fontWeight: 600 }}>가게 사이트 주소 또는 위치 주소</label>
        <div style={{ display: 'flex', gap: 8 }}>
          <input id="ad-input" value={input} onChange={(e) => setInput(e.target.value)} disabled={busy}
            placeholder="예) 혼밥식당 역삼점  /  서울 강남구 테헤란로 1  /  https://..."
            style={{ flex: 1, padding: 10, borderRadius: 10, border: '1px solid #ccc', fontSize: 15 }} />
          <button style={btn(true)} disabled={busy || !input.trim()}>{busy ? '만드는 중…' : '광고 만들기'}</button>
        </div>
        <small style={{ color: '#888' }}>네이버·인스타 링크는 못 읽을 때가 많아요. 그럴 땐 "상호명 + 동네"나 주소를 넣어 주세요.</small>
        {error && <p role="alert" style={{ color: '#c00', fontSize: 14, margin: 0 }}>{error}</p>}
      </form>

      {selected && (
        <section style={{ ...box, display: 'grid', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h2 style={{ fontSize: 16, margin: 0 }}>미리보기 · {selected.status === 'published' ? '✅ 게시 중' : '📝 초안'}</h2>
            <button style={btn()} onClick={() => setSelectedId(null)}>닫기</button>
          </div>
          <div style={{ maxWidth: 400 }}><AdCard ad={selected} /></div>

          <div>
            <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 6 }}>사진 고르기 (간판·로고가 잘 보이는 걸로)</div>
            {selected.photoCandidates.length === 0 ? (
              <small style={{ color: '#888' }}>구글에 사진이 없는 가게예요. 업종 아이콘으로 표시돼요.</small>
            ) : (
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {selected.photoCandidates.map((p) => (
                  <button key={p.name} onClick={() => patch({ photoName: p.name })} disabled={busy} title={p.attribution}
                    style={{ padding: 0, border: p.name === selected.photoName ? '3px solid #ff7a00' : '3px solid transparent', borderRadius: 10, cursor: 'pointer', background: 'none' }}>
                    <img src={photoUrl(p.name, 200)} alt="사진 후보" width={72} height={72} loading="lazy"
                      style={{ width: 72, height: 72, objectFit: 'cover', borderRadius: 7, display: 'block' }} />
                  </button>
                ))}
                <button onClick={() => patch({ photoName: null })} disabled={busy} style={{ ...btn(), width: 78, height: 78, fontSize: 12 }}>사진 없이</button>
              </div>
            )}
          </div>

          <div style={{ display: 'grid', gap: 6 }}>
            <label htmlFor="headline" style={{ fontSize: 14, fontWeight: 600 }}>광고 문구</label>
            <div style={{ display: 'flex', gap: 8 }}>
              <input id="headline" value={headline} onChange={(e) => setHeadline(e.target.value)}
                style={{ flex: 1, padding: 10, borderRadius: 10, border: '1px solid #ccc', fontSize: 15 }} />
              <button style={btn()} disabled={busy || headlineLen < 1 || headlineLen > HEADLINE_MAX || headline.trim() === selected.headline}
                onClick={() => patch({ headline })}>문구 저장</button>
            </div>
            <small style={{ color: headlineLen > HEADLINE_MAX ? '#c00' : '#888' }}>{headlineLen} / {HEADLINE_MAX}자</small>
          </div>

          <div style={{ display: 'flex', gap: 8 }}>
            {selected.status === 'draft' ? (
              <button style={btn(true)} disabled={busy} onClick={() => patch({ status: 'published' })}>게시</button>
            ) : (
              <button style={btn()} disabled={busy} onClick={() => patch({ status: 'draft' })}>게시 취소</button>
            )}
            <button style={{ ...btn(), color: '#c00' }} disabled={busy} onClick={remove}>삭제</button>
          </div>
        </section>
      )}

      <section style={box}>
        <h2 style={{ fontSize: 16, marginTop: 0 }}>전체 광고 ({ads.length})</h2>
        {ads.length === 0 ? (
          <small style={{ color: '#888' }}>아직 광고가 없어요.</small>
        ) : (
          <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: 6 }}>
            {ads.map((a) => (
              <li key={a.id}>
                <button onClick={() => setSelectedId(a.id)}
                  style={{ width: '100%', textAlign: 'left', padding: 10, borderRadius: 10, cursor: 'pointer',
                    border: a.id === selectedId ? '2px solid #ff7a00' : '1px solid #eee', background: '#fafafa' }}>
                  {a.status === 'published' ? '✅' : '📝'} <strong>{a.name}</strong> — {a.headline}
                  <span style={{ float: 'right', fontSize: 12, color: '#999' }}>{new Date(a.createdAt).toLocaleDateString('ko-KR')}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
