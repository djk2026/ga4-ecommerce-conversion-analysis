"""生成 GA4 原始事件 CSV 的数据概览。"""

import csv
import sys
from collections import Counter
from datetime import timedelta
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "raw_ga4_events.csv"
REPORT_PATH = ROOT / "outputs" / "数据概览.md"
EXPECTED_COLUMNS = (
    "event_date",
    "event_time",
    "event_name",
    "user_pseudo_id",
    "session_id",
    "device_category",
    "operating_system",
    "country",
    "city",
    "traffic_source",
    "traffic_medium",
    "purchase_revenue",
    "total_item_quantity",
)
ID_COLUMNS = ("user_pseudo_id", "session_id")
PROFILE_COLUMNS = ("event_date", "event_name", *ID_COLUMNS)


def inspect_csv(path):
    """独立读取 CSV 表头并按记录计数，支持带引号的换行内容。"""
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        columns = next(reader, None)
        if columns is None:
            raise ValueError("CSV 没有表头。")
        if len(columns) != len(EXPECTED_COLUMNS) or set(columns) != set(EXPECTED_COLUMNS):
            raise ValueError(f"CSV 表头与预期字段不符，实际字段为 {'、'.join(columns)}。")
        records = 0
        for row in reader:
            if len(row) != len(columns):
                raise ValueError(f"CSV 第 {reader.line_num:,} 行附近的字段数与表头不符。")
            records += 1
    if not records:
        raise ValueError("CSV 仅含表头，没有事件记录。")
    return columns, records


def profile_csv(path):
    daily_event_counts = Counter()
    blank_counts = Counter()
    records = 0

    with pd.read_csv(
        path,
        usecols=PROFILE_COLUMNS,
        dtype="string",
        na_filter=False,
        encoding="utf-8-sig",
        chunksize=100_000,
    ) as reader:
        for chunk in reader:
            raw_dates = chunk["event_date"]
            valid_format = raw_dates.str.fullmatch(r"(?:[0-9]{8}|[0-9]{4}-[0-9]{2}-[0-9]{2})")
            dates = pd.to_datetime(
                raw_dates.where(valid_format).str.replace("-", "", regex=False),
                format="%Y%m%d",
                errors="coerce",
            )
            invalid = dates.isna()
            if invalid.any():
                first_row = int(invalid.idxmax()) + 1
                raise ValueError(f"第 {first_row:,} 条数据记录的 event_date 为空或无效。")

            counts = pd.DataFrame({"date": dates, "event": chunk["event_name"]}).value_counts(sort=False)
            daily_event_counts.update({(date.date(), event): int(count) for (date, event), count in counts.items()})
            for column in ID_COLUMNS:
                blank_counts[column] += int(chunk[column].str.strip().eq("").sum())
            records += len(chunk)

    return records, daily_event_counts, blank_counts


def render_report(byte_count, columns, csv_records, pandas_records, daily_event_counts, blank_counts):
    date_counts = Counter()
    event_counts = Counter()
    event_day_counts = Counter()
    for (day, event), count in daily_event_counts.items():
        date_counts[day] += count
        event_counts[event] += count
        event_day_counts[event] += 1

    daily_total = sum(date_counts.values())
    event_total = sum(event_counts.values())
    if not csv_records == pandas_records == daily_total == event_total:
        raise ValueError("独立 CSV 计数、pandas 读入数、日期频次或事件频次不一致。")

    first_day = min(date_counts)
    last_day = max(date_counts)
    span = (last_day - first_day).days + 1
    calendar = [first_day + timedelta(days=offset) for offset in range(span)]
    missing = [day.isoformat() for day in calendar if day not in date_counts]
    full_weeks = [
        f"{day.isoformat()} 至 {(day + timedelta(days=6)).isoformat()}"
        for day in calendar
        if day.weekday() == 0 and all(day + timedelta(days=offset) in date_counts for offset in range(7))
    ]
    least = min(date_counts.values())
    most = max(date_counts.values())
    least_days = "、".join(day.isoformat() for day in calendar if date_counts.get(day) == least)
    most_days = "、".join(day.isoformat() for day in calendar if date_counts.get(day) == most)

    lines = [
        "# GA4 原始事件数据概览",
        "",
        "- [打开本地原始事件表 CSV](../data/raw/raw_ga4_events.csv)",
        "- 来源为 Google Merchandise Store 的 GA4 脱敏公开样本。[Google 数据说明](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)",
        "- 每条 CSV 数据记录对应一条导出的事件记录。日期以源字段 `event_date` 为准。",
        f"- CSV 大小 **{byte_count:,} 字节**，数据记录 **{csv_records:,} 条**，字段 **{len(columns)} 个**。",
        "",
        "## 日期覆盖",
        "",
        f"- 实际范围 {first_day.isoformat()} 至 {last_day.isoformat()}，覆盖 **{len(date_counts):,} / {span:,}** 个日历日。",
        f"- 范围内无事件记录的日期（{len(missing)} 天）为 {', '.join(missing) or '无'}。",
        f"- 周一到周日均有记录的周（{len(full_weeks)} 周）为 {'、'.join(full_weeks) or '无'}。",
        "- 按天、按周的覆盖只表示有关日期存在记录。各日事件是否齐全需结合源查询确认。",
        f"- 有记录的日期中，单日最少 **{least:,} 条**（{least_days}），最多 **{most:,} 条**（{most_days}）。",
        "",
        "## 事件频次",
        "",
        "| 事件名称 | 记录数 | 占全部记录 | 有记录的日历天数 |",
        "| --- | ---: | ---: | ---: |",
    ]
    event_labels = {}
    for event, count in sorted(event_counts.items(), key=lambda pair: (-pair[1], pair[0])):
        label = escape(event).replace("|", "&#124;").replace("\r", " ").replace("\n", " ")
        label = label or "（空字符串）"
        event_labels[event] = label
        lines.append(f"| {label} | {count:,} | {count / csv_records:.2%} | {event_day_counts[event]:,} / {span:,} |")

    lines.extend([
        "",
        "## 每日事件记录数",
        "",
        "表中的 0 表示 CSV 当天无该事件的记录。解读跨周漏斗前，先检查比较期间各步骤均有事件覆盖，再结合源查询确认覆盖是否可比。",
        "",
        "| " + " | ".join(["日期", *event_labels.values(), "全部记录"]) + " |",
        "| --- |" + " ---: |" * (len(event_labels) + 1),
    ])
    for day in calendar:
        event_cells = [f"{daily_event_counts[day, event]:,}" for event in event_labels]
        lines.append("| " + " | ".join([day.isoformat(), *event_cells, f"{date_counts[day]:,}"]) + " |")

    lines.extend([
        "",
        "## 字段与标识符",
        "",
        f"CSV 字段顺序为 {', '.join(f'`{column}`' for column in columns)}。",
        "",
        "标识符按原始文本读取。以下只统计空字符串及纯空白，`NULL` 等字面文本原样保留。",
        "",
        "| 字段 | 空白记录数 | 占全部记录 |",
        "| --- | ---: | ---: |",
    ])
    for column in ID_COLUMNS:
        count = blank_counts[column]
        lines.append(f"| `{column}` | {count:,} | {count / csv_records:.2%} |")

    lines.extend([
        "",
        "## 计数核对",
        "",
        f"独立 CSV 计数（{csv_records:,}）与 pandas 读入数（{pandas_records:,}）、按日汇总（{daily_total:,}）和按事件汇总（{event_total:,}）一致。所有计数均不含表头。",
        "",
    ])
    return "\n".join(lines)


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, prefix=".profile-", delete=False
    )
    temporary_path = Path(handle.name)
    try:
        with handle:
            handle.write(report)
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def main():
    try:
        before = RAW_PATH.stat()
        columns, csv_records = inspect_csv(RAW_PATH)
        pandas_records, daily_event_counts, blank_counts = profile_csv(RAW_PATH)
        after = RAW_PATH.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("读取过程中 CSV 发生变化，请重新运行。")
        report = render_report(before.st_size, columns, csv_records, pandas_records, daily_event_counts, blank_counts)
        write_report(REPORT_PATH, report)
    except (OSError, ValueError, csv.Error) as error:
        print(f"生成数据概览失败。{error}", file=sys.stderr)
        return 1

    print(f"已生成 {REPORT_PATH.relative_to(ROOT)}（{csv_records:,} 条事件记录）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
