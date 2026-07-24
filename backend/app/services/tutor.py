from __future__ import annotations

from .parser import concepts, sentences
from .retrieval import Hit, tokens


def answer(question: str, hits: list[Hit]) -> dict[str, object]:
    if not hits:
        return {
            "conclusion": "当前文档没有提供足够证据回答这个问题。",
            "explanation": "请换一种问法，或确认问题所需信息确实在原文中。",
            "evidence": [],
            "evidence_status": "原文未提供",
        }

    question_terms = set(tokens(question))
    candidates: list[tuple[int, str, Hit]] = []
    for hit in hits:
        for sentence in sentences(hit.body):
            overlap = len(question_terms.intersection(tokens(sentence)))
            candidates.append((overlap, sentence, hit))
    candidates.sort(key=lambda item: item[0], reverse=True)
    selected = candidates[:3]
    if not selected:
        selected = [(0, hit.body[:420], hit) for hit in hits[:2]]

    claims = [sentence for _, sentence, _ in selected]
    evidence = []
    seen: set[int] = set()
    for _, sentence, hit in selected:
        if hit.chunk_id in seen:
            continue
        seen.add(hit.chunk_id)
        evidence.append(
            {
                "chunk_id": hit.chunk_id,
                "chapter_id": hit.chapter_id,
                "chapter": hit.chapter_title,
                "paragraph": hit.position + 1,
                "quote": sentence[:520],
                "score": hit.score,
            }
        )

    strongest = selected[0][0]
    status = "原文明确说明" if strongest >= 2 else "根据原文推导"
    return {
        "conclusion": claims[0],
        "explanation": " ".join(claims[1:]) or "结论来自下列原文片段。",
        "evidence": evidence,
        "evidence_status": status,
    }


def explain_selection(selection: str) -> dict[str, object]:
    cleaned = " ".join(selection.split())
    terms = concepts(cleaned, 5)
    pieces = sentences(cleaned)
    return {
        "plain_language": (
            f"这段话的核心是在说明：{pieces[0]}"
            if pieces
            else "所选文本太短，暂时无法形成可靠解释。"
        ),
        "key_terms": terms,
        "steps": [
            f"先识别核心对象：{terms[0]}" if terms else "先识别这段话讨论的核心对象",
            "再区分作者陈述的事实、方法和结论",
            "最后回到原文检查适用条件与限制",
        ],
        "caveat": "这是基于所选原文的结构化改写，不补充原文之外的事实。",
    }
