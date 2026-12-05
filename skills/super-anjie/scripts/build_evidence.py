#!/usr/bin/env python3
"""Build the local evidence file from Cheng An Second Brain's registered units."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import re

import yaml


UNIT_FIELDS = {
    "SOL": ("solution_summary", "action_steps", "target_problem"),
    "OPI": ("core_claim", "why_it_matters", "claim_scope"),
    "CON": ("concept_definition", "concept_function", None),
    "CAS": ("case_summary", "case_result", None),
}
UNIT_ID = re.compile(r"(?:SOL|OPI|CON|CAS)-\d{8}-\d+")
RESTRICTED = re.compile(r"隐私|商业敏感|内部使用|不可发布|禁止外发|不宜外发|去敏|脱敏|保密")
IDENTIFIERS = re.compile(
    r"(?<!\d)1[3-9]\d{9}(?!\d)|[\w.+-]+@[a-z0-9.-]+\.[a-z]{2,}"
    r"|https?://|/Users/|身份证号|学员姓名|微信号|付款截图|订单编号|访问令牌|API[ _-]?KEY",
    re.IGNORECASE,
)
PERSONAL_SOURCE = re.compile(r"学员聊天|沟通记录|原始聊天|客户资料|订单|支付|花名册|企业微信导出")
DAILY_NEWS_SOURCE = "SRC-DEEPTECH-001"
DAILY_NEWS_TITLE = "每日硬科技资讯"


def clean(value, limit=220):
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split()).strip()
    if IDENTIFIERS.search(text):
        return ""
    if len(text) <= limit:
        return text
    parts = re.split(r"(?<=[。！？])", text[:limit])
    return "".join(parts[:-1]).strip() if len(parts) > 1 else ""


def clean_list(value, limit=6):
    items = value if isinstance(value, list) else [value]
    return list(dict.fromkeys(item for entry in items if (item := clean(entry))))[:limit]


def read_registered(registry_path):
    with registry_path.open(encoding="utf-8-sig", newline="") as source:
        return {row["source_id"]: row for row in csv.DictReader(source)}


def read_unit(path):
    if path.is_symlink():
        return None
    with path.open(encoding="utf-8") as stream:
        if stream.readline().strip() != "---":
            return None
        lines = []
        for line in stream:
            if line.strip() == "---":
                return yaml.safe_load("".join(lines))
            lines.append(line)
    return None


def make_evidence(unit, registry):
    if not isinstance(unit, dict):
        return "无结构化字段", None
    evidence_id = str(unit.get("id", ""))
    if not UNIT_ID.fullmatch(evidence_id) or unit.get("canonical") is not True or unit.get("quality_tier") != "已精修":
        return "跳过问题或非精修主单元", None
    privacy = str(unit.get("privacy_level", ""))
    commercial = str(unit.get("commercial_sensitivity", ""))
    permissions = f"{privacy} {commercial} {unit.get('publishability', '')}"
    if commercial == "高" or RESTRICTED.search(permissions):
        return "受限资料", None

    source_ids = unit.get("source_documents", [])
    if not source_ids or any(
        source_id not in registry
        or PERSONAL_SOURCE.search(f"{registry[source_id]['source_type']} {registry[source_id]['path']}")
        for source_id in source_ids
    ):
        return "无登记出处或涉及个人资料", None
    if any(
        source_id == DAILY_NEWS_SOURCE or DAILY_NEWS_TITLE in registry[source_id]["path"]
        for source_id in source_ids
    ):
        return "排除每日硬科技资讯", None

    kind = evidence_id.split("-", 1)[0]
    if kind == "CAS" and (privacy not in {"公开", "低"} or commercial not in {"低", "无"}):
        return "案例公开边界待核", None

    method_field, detail_field, context_field = UNIT_FIELDS[kind]
    title = clean(unit.get("title"), 120)
    method = clean(unit.get(method_field), 330)
    if not title or not method or IDENTIFIERS.search(str(unit.get(detail_field, ""))):
        return "缺有效摘编或疑似含敏感标识", None

    topics = clean_list(unit.get("themes"), 5)
    boundary = clean(unit.get("refinement_boundary"), 180)
    return "收录", {
        "id": evidence_id,
        "kind": kind,
        "topic": (topics or ["其他"])[0],
        "themes": topics,
        "title": title,
        "aliases": clean_list(unit.get("keywords"), 10),
        "method": method,
        "checks": clean_list(unit.get(detail_field), 4),
        "context": clean(unit.get(context_field), 180),
        "boundary": boundary,
        "sources": [{"unit_id": evidence_id, "source_id": source_id} for source_id in source_ids],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("second_brain", type=Path, help="01-第二大脑项目体系目录")
    parser.add_argument("output", type=Path, help="本地 evidence.jsonl 输出路径")
    args = parser.parse_args()

    root = args.second_brain.expanduser().resolve(strict=True)
    output = args.output.expanduser().resolve()
    if output.is_relative_to(root.parent):
        parser.error("输出须放在第二大脑项目以外。")
    registry = read_registered(root / "03-处理状态" / "来源注册表.csv")
    unit_root = root / "02-内容单元库"
    paths = sorted(
        path for path in unit_root.glob("*/*.md")
        if path.resolve().is_relative_to(unit_root) and UNIT_ID.match(path.name)
    )

    stats = Counter()
    entries = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        for path, unit in zip(paths, pool.map(read_unit, paths)):
            status, entry = make_evidence(unit, registry)
            stats[status] += 1
            if entry is None:
                continue
            evidence_id = entry["id"]
            if evidence_id in entries:
                raise ValueError(f"第二大脑含重复的主单元 ID：{evidence_id}")
            if not path.name.startswith(evidence_id + "_"):
                raise ValueError(f"主单元 ID 与文件名不一致：{evidence_id}")
            entries[evidence_id] = entry
    if not entries:
        raise ValueError("没有可用的已精修主单元。")

    with output.open("x", encoding="utf-8") as stream:
        for evidence_id, entry in sorted(entries.items()):
            stream.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(json.dumps({"units": len(entries), "selection": dict(stats)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
