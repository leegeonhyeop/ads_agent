import { HEADLINE_MAX, type PlaceCandidate } from './types';

export type InlineImage = { mimeType: string; base64: string };
export type AdCopy = { photoIndex: number | null; headline: string };

/** Alias that Google keeps pointed at its current Flash model. Override with env GEMINI_MODEL. */
export const DEFAULT_GEMINI_MODEL = 'gemini-flash-lite-latest';
const geminiUrl = (model: string) =>
  `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;

/** Length in user-visible characters (code points), so 한글 counts as 1. */
export const charLength = (s: string) => [...s].length;

const clip = (s: string, max: number) => [...s].slice(0, max).join('');

export function fallbackHeadline(place: PlaceCandidate): string {
  const long = `혼자 와도 편한 ${place.category}, ${place.name}`;
  if (charLength(long) <= HEADLINE_MAX) return long;
  const short = `혼밥하기 좋은 ${place.name}`;
  if (charLength(short) <= HEADLINE_MAX) return short;
  return clip(place.name, HEADLINE_MAX);
}

function prompt(place: PlaceCandidate, count: number): string {
  return [
    '너는 혼자 밥 먹는 사람(혼밥러)을 위한 앱 "혼밥 밥친구"의 광고 카드 편집자야.',
    `가게: ${place.name} (${place.category}), 주소: ${place.address}`,
    count > 0
      ? `아래 사진 ${count}장(0번부터) 중 간판, 로고, 가게 외관이 가장 잘 보이는 사진 번호를 골라. 없으면 가장 가게를 잘 보여주는 사진을 골라.`
      : '사진은 없어. photoIndex는 null로 해.',
    `혼밥러에게 이 가게를 추천하는 한국어 광고 문구 한 줄을 ${HEADLINE_MAX}자 이내로 써.`,
    '사진이나 정보에 없는 사실(가격, 할인, 순위, 수상, "최고" 같은 단정)은 지어내지 마.',
    '반드시 JSON으로만 답해: {"photoIndex": 숫자 또는 null, "headline": "문구"}',
  ].join('\n');
}

export async function writeAd(
  place: PlaceCandidate,
  images: InlineImage[],
  opts: { apiKey?: string; fetchFn: typeof fetch; model?: string },
): Promise<AdCopy> {
  const fallback: AdCopy = { photoIndex: images.length ? 0 : null, headline: fallbackHeadline(place) };
  if (!opts.apiKey) return fallback;

  let parsed: { photoIndex?: unknown; headline?: unknown };
  try {
    const res = await opts.fetchFn(geminiUrl(opts.model || DEFAULT_GEMINI_MODEL), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'x-goog-api-key': opts.apiKey },
      signal: AbortSignal.timeout(20_000),
      body: JSON.stringify({
        contents: [
          {
            role: 'user',
            parts: [
              { text: prompt(place, images.length) },
              ...images.map((im) => ({ inlineData: { mimeType: im.mimeType, data: im.base64 } })),
            ],
          },
        ],
        generationConfig: { responseMimeType: 'application/json', temperature: 0.7 },
      }),
    });
    if (!res.ok) throw new Error(`Gemini HTTP ${res.status}: ${(await res.text()).slice(0, 300)}`);
    const data = (await res.json()) as { candidates?: { content?: { parts?: { text?: string }[] } }[] };
    const text = data.candidates?.[0]?.content?.parts?.map((p) => p.text ?? '').join('') ?? '';
    const raw: unknown = JSON.parse(text);
    const obj = Array.isArray(raw) ? raw[0] : raw;
    if (typeof obj !== 'object' || obj === null) throw new Error(`Gemini returned non-object JSON: ${text.slice(0, 100)}`);
    parsed = obj as typeof parsed;
  } catch (e) {
    console.warn('[ad-agent] Gemini failed, using fallback', e);
    return fallback;
  }

  const idx = parsed.photoIndex;
  const photoIndex =
    images.length === 0 ? null : Number.isInteger(idx) && (idx as number) >= 0 && (idx as number) < images.length ? (idx as number) : 0;

  const h = typeof parsed.headline === 'string' ? parsed.headline.trim() : '';
  const headline = h && charLength(h) <= HEADLINE_MAX ? h : fallback.headline;

  return { photoIndex, headline };
}
