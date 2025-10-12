export type NS = 'macro' | 'firm' | 'household';
export type Hit = { ns: NS; text: string; meta?: any; sim?: number; score?: number };

const RAG_BASE = process.env.RAG_BASE || process.env.LOCAL_AI_BASE || 'http://localhost:8008';

type RagResponse = {
  hits: Array<{
    ns: NS;
    text: string;
    score?: number;
    meta?: Record<string, any>;
  }>;
};

export async function searchRAG(q: string, roles: ('eco' | 'firm' | 'house')[], k = 3): Promise<Hit[]> {
  const body = {
    query: q,
    roles: Array.from(new Set(roles)),
    top_k: k
  };

  try {
    const res = await fetch(`${RAG_BASE}/rag/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });
    if (!res.ok) {
      const txt = await res.text();
      throw new Error(`RAG HTTP ${res.status}: ${txt}`);
    }
    const data = (await res.json()) as RagResponse;
    return (data.hits || []).map((hit) => ({
      ns: hit.ns,
      text: hit.text,
      meta: hit.meta,
      sim: hit.score,
      score: hit.score
    }));
  } catch (err) {
    console.error('[RAG] search failed, falling back to empty list:', err);
    return [];
  }
}
