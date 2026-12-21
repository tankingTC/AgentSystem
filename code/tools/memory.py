"""RAG 记忆模块（优化版，对应论文 5.5）。

检索链路：查询改写 → 关键词(BM25 简化) + 向量并行召回 → 融合 →
记忆权重加权 → 重排序 top-k。记忆分 working/episodic/longterm 三层，
支持摘要沉淀与权重衰减；嵌入优先 API，离线用字符哈希向量。
"""
from __future__ import annotations

import json
import re

import numpy as np

from db.database import get_conn

VECTOR_DIM = 256
STOPWORDS = {"的", "了", "一下", "吗", "呢", "请", "把", "在", "和", "是"}


# ---------- 切分 ----------

def split_text(text: str, max_len: int = 120) -> list[str]:
    sentences = [s.strip() for s in re.split(r"[。！？\n]", text) if s.strip()]
    chunks: list[str] = []
    for s in sentences:
        while len(s) > max_len:
            chunks.append(s[:max_len]); s = s[max_len:]
        if s:
            chunks.append(s)
    return chunks


# ---------- 向量化 ----------

def _bigrams(text: str) -> list[str]:
    t = re.sub(r"\s+", "", text)
    return [t[i:i + 2] for i in range(len(t) - 1)] if len(t) >= 2 else ([t] if t else [])


def hash_vector(text: str, dim: int = VECTOR_DIM) -> np.ndarray:
    vec = np.zeros(dim, dtype=np.float32)
    for gram in _bigrams(text):
        vec[hash(gram) % dim] += 1.0
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def vectorize(texts: list[str]) -> np.ndarray:
    try:
        from config import use_llm
        if use_llm():
            from intelligence.llm_client import embed
            api_vec = embed(texts)
            if api_vec is not None:
                arr = np.array(api_vec, dtype=np.float32)
                norms = np.linalg.norm(arr, axis=1, keepdims=True)
                norms[norms == 0] = 1
                return arr / norms
    except Exception:
        pass
    return np.vstack([hash_vector(t) for t in texts])


# ---------- 查询改写 ----------

def rewrite_query(query: str) -> list[str]:
    variants = {query}
    cleaned = "".join(c for c in query if c not in STOPWORDS)
    if cleaned and cleaned != query:
        variants.add(cleaned)
    # 时间/会议类查询做语义扩展
    if "会" in query:
        variants.add(query.replace("会", "会议"))
    if "周报" in query:
        variants.add("项目周报")
    return list(variants)


# ---------- 关键词打分（BM25 简化） ----------

def keyword_score(query: str, chunk: str) -> float:
    q_grams = set(_bigrams(query))
    if not q_grams:
        return 0.0
    c_grams = _bigrams(chunk)
    hits = sum(1 for g in c_grams if g in q_grams)
    return hits / (len(c_grams) + 1e-6)


# ---------- 写入与分层 ----------

def build_memory(email_id: int, mem_type: str = "episodic") -> int:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT subject, body FROM emails WHERE id=?", [email_id]).fetchone()
        if row is None:
            return 0
        chunks = split_text(f"{row['subject']}。{row['body']}")
        if not chunks:
            return 0
        vectors = vectorize(chunks)
        conn.execute("DELETE FROM memory_chunks WHERE email_id=?", [email_id])
        for chunk, vec in zip(chunks, vectors):
            conn.execute(
                """INSERT INTO memory_chunks
                   (email_id, chunk_text, embedding, mem_type, weight)
                   VALUES (?, ?, ?, ?, 1.0)""",
                [email_id, chunk, json.dumps(vec.tolist()), mem_type])
        conn.commit()
    return len(chunks)


# ---------- 混合召回 + 重排序 ----------

def recall(query: str, top_k: int = 3) -> list[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM memory_chunks").fetchall()
    if not rows:
        return []

    stored = np.array([json.loads(r["embedding"]) for r in rows], dtype=np.float32)
    queries = rewrite_query(query)
    q_vecs = vectorize(queries)

    fused: dict[int, float] = {}
    for q, qv in zip(queries, q_vecs):
        v_scores = stored @ qv  # 向量余弦
        for i, r in enumerate(rows):
            ks = keyword_score(q, r["chunk_text"])
            score = 0.55 * float(v_scores[i]) + 0.45 * ks
            # 记忆权重：longterm 沉淀降权，working 加权
            weight = r["weight"] * (1.1 if r["mem_type"] == "working" else
                                    0.9 if r["mem_type"] == "longterm" else 1.0)
            fused[i] = max(fused.get(i, 0.0), score * weight)

    order = sorted(fused, key=fused.get, reverse=True)
    return [rows[i]["chunk_text"] for i in order[:top_k] if fused[i] > 0]


def context_for(query: str, top_k: int = 3) -> str:
    snippets = recall(query, top_k)
    return "\n".join(f"[相关记忆] {s}" for s in snippets)


def recall_scored(query: str, top_k: int = 5) -> list[dict]:
    """带评分明细的混合检索，供工作台“记忆检索”面板展示。

    与 recall 保持相同的权重口径（向量 0.55 / 关键词 0.45、记忆类型加权），
    但返回来源邮件、类型与分项分数；对嵌入维度不一致的旧数据自动降级为
    仅关键词打分，避免切换嵌入模型后维度不匹配导致报错。
    """
    query = (query or "").strip()
    if not query:
        return []
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT m.id, m.email_id, m.chunk_text, m.embedding,
                      m.mem_type, m.weight, e.subject
               FROM memory_chunks m
               LEFT JOIN emails e ON e.id = m.email_id"""
        ).fetchall()
    if not rows:
        return []

    queries = rewrite_query(query)
    try:
        q_vecs = vectorize(queries)
        q_dim = q_vecs.shape[1]
    except Exception:
        q_vecs, q_dim = None, -1

    results: list[dict] = []
    for r in rows:
        kw_best = 0.0
        for q in queries:
            kw_best = max(kw_best, keyword_score(q, r["chunk_text"]))

        vec_best = 0.0
        if q_vecs is not None and r["embedding"]:
            try:
                vec = np.asarray(json.loads(r["embedding"]), dtype=np.float32)
            except (ValueError, TypeError):
                vec = None
            if vec is not None and vec.ndim == 1 and vec.shape[0] == q_dim:
                norm = np.linalg.norm(vec)
                if norm > 0:
                    sims = (vec / norm) @ q_vecs.T  # 与各查询变体的余弦相似度
                    vec_best = float(np.max(sims))

        score = 0.55 * vec_best + 0.45 * kw_best
        type_factor = (1.1 if r["mem_type"] == "working"
                       else 0.9 if r["mem_type"] == "longterm" else 1.0)
        score *= float(r["weight"]) * type_factor

        if score > 0:
            results.append({
                "memory_id": r["id"],
                "email_id": r["email_id"],
                "subject": r["subject"],
                "text": r["chunk_text"],
                "mem_type": r["mem_type"],
                "score": round(score, 4),
                "vec_score": round(vec_best, 4),
                "kw_score": round(kw_best, 4),
            })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]


# ---------- 记忆沉淀与衰减 ----------

def consolidate() -> dict:
    """把 episodic 记忆按邮件摘要压缩为 longterm，并对旧记忆衰减。"""
    with get_conn() as conn:
        email_ids = [r["email_id"] for r in conn.execute(
            "SELECT DISTINCT email_id FROM memory_chunks WHERE mem_type='episodic'"
        ).fetchall()]
        moved = 0
        for eid in email_ids:
            rows = conn.execute(
                "SELECT chunk_text FROM memory_chunks WHERE email_id=? AND mem_type='episodic'",
                [eid]).fetchall()
            summary = "；".join(r["chunk_text"] for r in rows[:2])
            vec = vectorize([summary])[0]
            conn.execute(
                """INSERT INTO memory_chunks
                   (email_id, chunk_text, embedding, mem_type, weight)
                   VALUES (?, ?, ?, 'longterm', 0.9)""",
                [eid, summary, json.dumps(vec.tolist())])
            conn.execute(
                "DELETE FROM memory_chunks WHERE email_id=? AND mem_type='episodic'",
                [eid])
            moved += 1
        conn.commit()
    return {"consolidated_emails": moved}
