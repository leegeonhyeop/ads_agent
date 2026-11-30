import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { AdCard } from './types';

/** Where ad cards are kept. Swap the implementation in getStore() to use the site's own DB. */
export interface AdStore {
  list(): Promise<AdCard[]>;
  get(id: string): Promise<AdCard | null>;
  save(card: AdCard): Promise<void>;
  remove(id: string): Promise<boolean>;
}

/**
 * Local JSON file store. Good for local development only:
 * Vercel's filesystem is read-only/ephemeral, so production needs a DB-backed AdStore.
 */
export class JsonFileStore implements AdStore {
  private queue: Promise<unknown> = Promise.resolve();

  constructor(private readonly filePath = path.join(process.cwd(), 'data', 'ads.json')) {}

  private async read(): Promise<AdCard[]> {
    try {
      return JSON.parse(await fs.readFile(this.filePath, 'utf8')) as AdCard[];
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code === 'ENOENT') return [];
      throw e;
    }
  }

  private async write(cards: AdCard[]): Promise<void> {
    await fs.mkdir(path.dirname(this.filePath), { recursive: true });
    const tmp = `${this.filePath}.${process.pid}.${Date.now()}.tmp`;
    await fs.writeFile(tmp, JSON.stringify(cards, null, 2), 'utf8');
    await fs.rename(tmp, this.filePath);
  }

  /** Serialize read-modify-write so two quick saves don't overwrite each other. */
  private mutate<T>(fn: (cards: AdCard[]) => Promise<T> | T): Promise<T> {
    const run = this.queue.then(async () => fn(await this.read()));
    this.queue = run.catch(() => undefined);
    return run;
  }

  list() {
    return this.read();
  }

  async get(id: string) {
    return (await this.read()).find((c) => c.id === id) ?? null;
  }

  save(card: AdCard) {
    return this.mutate(async (cards) => {
      const i = cards.findIndex((c) => c.id === card.id);
      if (i >= 0) cards[i] = card;
      else cards.push(card);
      await this.write(cards);
    });
  }

  remove(id: string) {
    return this.mutate(async (cards) => {
      const next = cards.filter((c) => c.id !== id);
      if (next.length === cards.length) return false;
      await this.write(next);
      return true;
    });
  }
}

let store: AdStore | null = null;

/** ★ 교체 지점: 팀원 사이트의 DB(Supabase 등)로 바꿀 때 여기서 다른 AdStore를 돌려주세요. */
export function getStore(): AdStore {
  store ??= new JsonFileStore();
  return store;
}
