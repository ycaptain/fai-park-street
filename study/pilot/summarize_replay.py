"""Render paired passenger outcomes from the January or February replay."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from replay import POLICIES

NAMES = dict(zip(POLICIES, ("时刻表", "10 分钟缓冲", "最新晚点", "时刻表主动重搜")))


def summarize(results, queries):
    records = {(r["query"], r["policy"]): r for r in results}
    expected = {(i, p) for i in range(1, len(queries) + 1) for p in POLICIES}
    if not queries or len(records) != len(results) or records.keys() != expected:
        raise ValueError("Expected one result per query and policy")
    groups = {}
    for i, q in enumerate(queries, 1):
        if any(records[i, p]["day"] != q["day"] for p in POLICIES):
            raise ValueError(f"Query {i} date mismatch")
        # Use the common timetable policy before observing any outcomes.
        route = records[i, "timetable"]["trace"][0]["route"]
        if len(route) == 2:
            slack = route[1][0][3] - route[0][1][3]
            groups[i] = (
                "5 至不足 10 分钟"
                if 300 <= slack < 600
                else ("至少 10 分钟" if slack >= 600 else "不足 5 分钟")
            )
        else:
            groups[i] = "初始路线非两段"

    lines = [
        f"# 列车换乘回放结果（{len(queries)} 条查询）",
        "",
        "|策略|按时限到达|失接次数|实际换乘总次数|展开状态总数|单次搜索耗时中位数（毫秒）|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for policy in POLICIES:
        rows = [records[i, policy] for i in groups]
        times = [1000 * t for r in rows for t in r["search_seconds"]]
        lines.append(
            f"|{NAMES[policy]}|{sum(r['status'] == 'completed' for r in rows)}|"
            f"{sum(r['missed_transfers'] for r in rows)}|"
            f"{sum(max(0, r['boards'] - 1) for r in rows)}|"
            f"{sum(r['expanded'] for r in rows)}|{median(times):.2f}|"
        )
    lines.extend(
        [
            "",
            "展开数含初次规划与后续重搜。耗时仅计搜索，使用轨迹记录的本机测量值。",
            "",
            "## 同一查询内的到达差异",
            "",
            "时间差取最新晚点策略减对照，负值表示更早。快、平、慢与中位数只计双方到达的查询。",
            "",
            "|对照|分组|查询数|双方到达|仅最新晚点到达|仅对照到达|双方未到达|任一方缺观测¹|快 / 平 / 慢|时间差中位数（秒）|",
            "|---|---|---:|---:|---:|---:|---:|---:|---|---:|",
        ]
    )
    for policy in ("fixed_buffer", "proactive_schedule", "timetable"):
        for group in ["全部", *sorted(set(groups.values()))]:
            counts = Counter()
            diffs = []
            for i, category in groups.items():
                if group != "全部" and group != category:
                    continue
                a, b = records[i, "last_delay"], records[i, policy]
                pair = (a["status"] == "completed", b["status"] == "completed")
                counts[pair] += 1
                counts["missing"] += "missing_observation" in (a["status"], b["status"])
                if all(pair):
                    diffs.append(a["arrival"] - b["arrival"])
            both, only_a, only_b, neither = (
                counts[k] for k in ((1, 1), (1, 0), (0, 1), (0, 0))
            )
            speed = f"{sum(d < 0 for d in diffs)} / {diffs.count(0)} / {sum(d > 0 for d in diffs)}"
            lines.append(
                f"|{NAMES[policy]}|{group}|{both + only_a + only_b + neither}|{both}|"
                f"{only_a}|{only_b}|{neither}|{counts['missing']}|{speed}|"
                f"{median(diffs) if diffs else '—'}|"
            )
    lines += [
        "",
        "分组采用每条查询首次时刻表决策的计划换乘间隔。¹缺观测是回放终态，与前四种完成情况重叠。",
    ]
    diffs = []
    for i in groups:
        active, static = records[i, "proactive_schedule"], records[i, "timetable"]
        if active["status"] == static["status"] == "completed":
            diffs.append(active["arrival"] - static["arrival"])
    lines += [
        "",
        "## 单独检验主动重搜",
        "",
        f"比较两种只用时刻表预测的策略，双方均到达的查询有 {len(diffs)} 条。"
        f"主动重搜更早 {sum(d < 0 for d in diffs)} 条，同时 {diffs.count(0)} 条，"
        f"更晚 {sum(d > 0 for d in diffs)} 条。",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("queries", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.queries.read_text())
    queries = manifest["queries"] if isinstance(manifest, dict) else manifest
    print(summarize(json.loads(args.results.read_text()), queries), end="")
