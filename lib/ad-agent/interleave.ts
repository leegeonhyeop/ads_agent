export type Interleaved<T, A> = { type: 'item'; item: T } | { type: 'ad'; ad: A };

export const DEFAULT_AD_EVERY = 5;

/**
 * Insert one ad after every `every` items, in order, until ads run out.
 * Never adds an ad after the last item.
 */
export function interleaveAds<T, A>(items: T[], ads: A[], every = DEFAULT_AD_EVERY): Interleaved<T, A>[] {
  const step = Number.isInteger(every) && every >= 1 ? every : DEFAULT_AD_EVERY;
  const out: Interleaved<T, A>[] = [];
  let next = 0;
  items.forEach((item, i) => {
    out.push({ type: 'item', item });
    const isBoundary = (i + 1) % step === 0;
    const isLast = i === items.length - 1;
    if (isBoundary && !isLast && next < ads.length) out.push({ type: 'ad', ad: ads[next++] });
  });
  return out;
}
