#!/usr/bin/env python3
"""Search the local Cheng An knowledge export without writing to it."""

import argparse
import json
import sys
import unicodedata
from pathlib import Path


DEFAULT_DB = Path(__file__).resolve().parents[1] / "references" / "knowledge.jsonl"
SOURCE_FIELDS = ("id", "title", "path", "categories")


def normalize(text):
    return unicodedata.normalize("NFKC", " ".join(text.split())).casefold()


def read_chunks(database):
    with database.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                chunk = json.loads(line)
                if any(
                    not isinstance(chunk[key], str)
                    for key in ("id", "title", "path", "content")
                ):
                    raise TypeError
                if not isinstance(chunk["categories"], list) or any(
                    not isinstance(category, str) for category in chunk["categories"]
                ):
                    raise TypeError
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"知识库第 {line_number} 行的片段格式有误。") from None
            yield chunk


def search(chunks, terms, limit):
    ranked = []
    for chunk in chunks:
        fields = (
            (normalize(chunk["title"]), 6),
            (normalize(" ".join(chunk["categories"])), 4),
            (normalize(chunk["path"]), 2),
            (normalize(chunk["content"]), 1),
        )
        weights = {term: sum(weight for field, weight in fields if term in field) for term in terms}
        matched_terms = [term for term, weight in weights.items() if weight]
        if not matched_terms:
            continue
        paragraphs = [line.strip() for line in chunk["content"].splitlines() if line.strip()]
        excerpt = max(
            paragraphs,
            key=lambda line: sum(term in normalize(line) for term in matched_terms),
            default="",
        )
        result = {key: chunk[key] for key in SOURCE_FIELDS}
        result.update(matched_terms=matched_terms, excerpt=excerpt[:240])
        ranked.append((len(matched_terms), sum(weights.values()), result))

    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]["id"]))
    return [result for _, _, result in ranked[:limit]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="*", help="关键词，每个短语作为一个参数")
    parser.add_argument("--id", help="按片段 ID 回读内容")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="同结构的本地 JSONL 知识库")
    parser.add_argument("--limit", type=int, choices=range(1, 11), default=5)
    args = parser.parse_args()

    terms = list(dict.fromkeys(normalize(term) for term in args.terms if term.strip()))
    if bool(args.id) == bool(terms):
        parser.error("请提供关键词或一个片段 ID。")

    try:
        database = args.db.expanduser().resolve(strict=True)
        chunks = list(read_chunks(database))
        if not chunks:
            raise ValueError("知识库导出为空。")
        if args.id:
            hits = [
                {key: chunk[key] for key in (*SOURCE_FIELDS, "content")}
                for chunk in chunks
                if chunk["id"] == args.id
            ]
            if len(hits) > 1:
                raise ValueError("知识库存在重复片段 ID。")
        else:
            hits = search(chunks, terms, args.limit)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"无法读取程安知识库：{error}", file=sys.stderr)
        return 2

    print(json.dumps({"database": str(database), "hits": hits}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
