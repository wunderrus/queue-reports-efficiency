from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SUMMARY_DIR = PROJECT_ROOT / "summary_output"
DEFAULT_OUTPUT_NAME = "dashboard.html"

SUMMARY_SHEET_NAME = "Сводка"
DATE_PREFIX = "summary_"
DATE_SUFFIX = ".xlsx"

COLUMN_EMPLOYEE = "Сотрудник"
COLUMN_OPERATION = "Тип операции"
COLUMN_CLIENTS = "Кол-во клиентов"
COLUMN_MIN_TIME = "Мин. время, сек"
COLUMN_MAX_TIME = "Макс. время, сек"
COLUMN_AVG_TIME = "Среднее время, сек"
COLUMN_CATEGORY = "Категория"
COLUMN_SPEED_INDEX = "Индекс скорости"
LEGACY_COLUMN_SPEED_INDEX = "Индекс скорости, %"

REQUIRED_COLUMNS: tuple[str, ...] = (
    COLUMN_EMPLOYEE,
    COLUMN_OPERATION,
    COLUMN_CLIENTS,
    COLUMN_MIN_TIME,
    COLUMN_MAX_TIME,
    COLUMN_AVG_TIME,
    COLUMN_CATEGORY,
)


def main() -> int:
    args = parse_args()
    summary_dir = args.summary_dir.resolve()
    output_path = args.output.resolve() if args.output else summary_dir / DEFAULT_OUTPUT_NAME

    dashboard_data = build_dashboard_data(summary_dir)
    html = render_dashboard_html(dashboard_data)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")

    print(f"Dashboard created: {output_path}")
    print(f"Dates: {len(dashboard_data['dates'])}")
    print(f"Rows: {sum(len(day['rows']) for day in dashboard_data['dates'])}")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Создает автономный HTML-дашборд по итоговым Excel-отчетам summary_*.xlsx.",
    )
    parser.add_argument(
        "--summary-dir",
        type=Path,
        default=DEFAULT_SUMMARY_DIR,
        help=f"Папка с итоговыми Excel-файлами. По умолчанию: {DEFAULT_SUMMARY_DIR}",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Путь для dashboard.html. По умолчанию создается внутри summary-dir.",
    )
    return parser.parse_args()


def build_dashboard_data(summary_dir: Path) -> dict[str, Any]:
    files = discover_summary_files(summary_dir)
    dates = [read_summary_file(path) for path in files]

    return {
        "generatedFrom": str(summary_dir),
        "dates": dates,
    }


def discover_summary_files(summary_dir: Path) -> list[Path]:
    if not summary_dir.exists():
        raise FileNotFoundError(f"Папка итоговых отчетов не найдена: {summary_dir}")

    files = [
        path
        for path in sorted(summary_dir.glob(f"{DATE_PREFIX}*{DATE_SUFFIX}"))
        if path.is_file() and not path.name.startswith("~$")
    ]
    if not files:
        raise FileNotFoundError(f"В папке {summary_dir} не найдено файлов summary_*.xlsx")
    return files


def read_summary_file(path: Path) -> dict[str, Any]:
    summary_date = extract_date_from_summary_name(path)
    frame = pd.read_excel(path, sheet_name=SUMMARY_SHEET_NAME)
    validate_summary_frame(frame, path)

    normalized = normalize_summary_frame(frame)
    rows = normalized.to_dict(orient="records")

    return {
        "date": summary_date,
        "fileName": path.name,
        "rows": rows,
        "stats": calculate_date_stats(normalized),
    }


def extract_date_from_summary_name(path: Path) -> str:
    name = path.name
    if name.startswith(DATE_PREFIX) and name.endswith(DATE_SUFFIX):
        return name[len(DATE_PREFIX) : -len(DATE_SUFFIX)]
    return path.stem


def validate_summary_frame(frame: pd.DataFrame, path: Path) -> None:
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"{path.name}: отсутствуют колонки: {', '.join(missing_columns)}")


def normalize_summary_frame(frame: pd.DataFrame) -> pd.DataFrame:
    working = frame.copy()
    if COLUMN_SPEED_INDEX not in working.columns and LEGACY_COLUMN_SPEED_INDEX in working.columns:
        working[COLUMN_SPEED_INDEX] = working[LEGACY_COLUMN_SPEED_INDEX]
    elif COLUMN_SPEED_INDEX not in working.columns:
        working[COLUMN_SPEED_INDEX] = pd.NA

    for column in (COLUMN_EMPLOYEE, COLUMN_OPERATION, COLUMN_CATEGORY):
        working[column] = working[column].fillna("").astype(str)

    for column in (COLUMN_CLIENTS, COLUMN_MIN_TIME, COLUMN_MAX_TIME, COLUMN_AVG_TIME, COLUMN_SPEED_INDEX):
        working[column] = pd.to_numeric(working[column], errors="coerce").fillna(0)

    working[COLUMN_CLIENTS] = working[COLUMN_CLIENTS].astype(int)
    for column in (COLUMN_MIN_TIME, COLUMN_MAX_TIME, COLUMN_AVG_TIME, COLUMN_SPEED_INDEX):
        working[column] = working[column].round(2)

    return working.loc[
        :,
        (
            COLUMN_EMPLOYEE,
            COLUMN_OPERATION,
            COLUMN_CLIENTS,
            COLUMN_MIN_TIME,
            COLUMN_MAX_TIME,
            COLUMN_AVG_TIME,
            COLUMN_CATEGORY,
            COLUMN_SPEED_INDEX,
        ),
    ]


def calculate_date_stats(frame: pd.DataFrame) -> dict[str, Any]:
    total_clients = int(frame[COLUMN_CLIENTS].sum())
    employee_count = int(frame[COLUMN_EMPLOYEE].nunique())
    operation_count = int(frame[COLUMN_OPERATION].nunique())
    weighted_avg_time = calculate_weighted_average(frame, COLUMN_AVG_TIME, COLUMN_CLIENTS)
    category_counts = {
        category: int(count)
        for category, count in frame[COLUMN_CATEGORY].value_counts().sort_index().items()
    }

    return {
        "totalClients": total_clients,
        "employeeCount": employee_count,
        "operationCount": operation_count,
        "rowCount": int(len(frame)),
        "weightedAvgTime": round(weighted_avg_time, 2),
        "categoryCounts": category_counts,
    }


def calculate_weighted_average(frame: pd.DataFrame, value_column: str, weight_column: str) -> float:
    total_weight = frame[weight_column].sum()
    if total_weight == 0:
        return 0.0
    return float((frame[value_column] * frame[weight_column]).sum() / total_weight)


def render_dashboard_html(data: dict[str, Any]) -> str:
    embedded_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    embedded_json = embedded_json.replace("</", "<\\/")

    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Обзор эффективности сотрудников</title>
  <style>
    :root {{
      color-scheme: light;
      --page: #f6f7f2;
      --ink: #1d2528;
      --muted: #667276;
      --line: #d7ddd7;
      --panel: #ffffff;
      --teal: #167c80;
      --green: #2f7d4f;
      --amber: #b76d1d;
      --red: #b54a4a;
      --blue: #3d6f9f;
      --shadow: 0 14px 34px rgba(29, 37, 40, 0.10);
    }}

    * {{ box-sizing: border-box; }}

    body {{
      margin: 0;
      background: var(--page);
      color: var(--ink);
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 15px;
      line-height: 1.45;
      letter-spacing: 0;
    }}

    button,
    input,
    select {{
      font: inherit;
      letter-spacing: 0;
    }}

    .topbar {{
      background: #ffffff;
      border-bottom: 1px solid var(--line);
    }}

    .topbar-inner {{
      width: min(1440px, calc(100% - 32px));
      margin: 0 auto;
      padding: 18px 0;
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 16px;
      align-items: end;
    }}

    h1 {{
      margin: 0;
      font-size: 26px;
      font-weight: 700;
    }}

    .source-note {{
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 13px;
    }}

    .container {{
      width: min(1440px, calc(100% - 32px));
      margin: 0 auto;
      padding: 18px 0 32px;
    }}

    .date-tabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      justify-content: flex-end;
    }}

    .date-tab,
    .view-button {{
      min-height: 36px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      color: var(--ink);
      padding: 7px 12px;
      cursor: pointer;
    }}

    .date-tab.active,
    .view-button.active {{
      background: var(--teal);
      border-color: var(--teal);
      color: #fff;
    }}

    .stats-grid {{
      display: grid;
      grid-template-columns: repeat(5, minmax(150px, 1fr));
      gap: 12px;
      margin: 18px 0;
    }}

    .stat-card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px;
      box-shadow: var(--shadow);
    }}

    .stat-label {{
      color: var(--muted);
      font-size: 13px;
    }}

    .stat-value {{
      margin-top: 6px;
      font-size: 27px;
      font-weight: 700;
    }}

    .filters {{
      display: grid;
      grid-template-columns: minmax(220px, 1.5fr) repeat(3, minmax(170px, 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }}

    .filters input,
    .filters select {{
      width: 100%;
      min-height: 40px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      color: var(--ink);
      padding: 8px 10px;
    }}

    .views {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;
    }}

    .panel {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }}

    .panel-head {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
    }}

    .panel-title {{
      margin: 0;
      font-size: 18px;
    }}

    .count-note {{
      color: var(--muted);
      font-size: 13px;
    }}

    .table-wrap {{
      overflow: auto;
      max-height: 620px;
    }}

    table {{
      width: 100%;
      border-collapse: collapse;
      min-width: 920px;
    }}

    th,
    td {{
      padding: 10px 12px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      white-space: nowrap;
    }}

    th {{
      position: sticky;
      top: 0;
      z-index: 1;
      background: #eef4f0;
      color: #243035;
      cursor: pointer;
      font-weight: 700;
    }}

    td.num,
    th.num {{
      text-align: right;
      font-variant-numeric: tabular-nums;
    }}

    tr:hover td {{
      background: #fafbf7;
    }}

    .badge {{
      display: inline-grid;
      min-width: 28px;
      height: 28px;
      place-items: center;
      border-radius: 999px;
      font-weight: 700;
    }}

    .badge-a {{ background: #dff1e5; color: var(--green); }}
    .badge-b {{ background: #fff0d7; color: var(--amber); }}
    .badge-c {{ background: #f8dddd; color: var(--red); }}

    .cards-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
      gap: 12px;
      padding: 14px;
    }}

    .metric-card {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 13px;
      background: #fff;
    }}

    .metric-title {{
      font-weight: 700;
      margin-bottom: 10px;
    }}

    .metric-row {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      color: var(--muted);
      margin: 5px 0;
    }}

    .bar {{
      height: 9px;
      background: #edf0ec;
      border-radius: 999px;
      overflow: hidden;
      margin-top: 10px;
    }}

    .bar-fill {{
      height: 100%;
      background: var(--teal);
      width: 0;
    }}

    .hidden {{
      display: none !important;
    }}

    @media (max-width: 980px) {{
      .topbar-inner {{
        grid-template-columns: 1fr;
        align-items: start;
      }}

      .date-tabs {{
        justify-content: flex-start;
      }}

      .stats-grid,
      .filters {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}
    }}

    @media (max-width: 640px) {{
      .topbar-inner,
      .container {{
        width: min(100% - 20px, 1440px);
      }}

      h1 {{
        font-size: 22px;
      }}

      .stats-grid,
      .filters {{
        grid-template-columns: 1fr;
      }}

      .stat-value {{
        font-size: 24px;
      }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div>
        <h1>Обзор эффективности сотрудников</h1>
        <p class="source-note" id="sourceNote"></p>
      </div>
      <nav class="date-tabs" id="dateTabs" aria-label="Даты отчетов"></nav>
    </div>
  </header>

  <main class="container">
    <section class="stats-grid" id="statsGrid"></section>

    <section class="filters" aria-label="Фильтры">
      <input id="searchInput" type="search" placeholder="Поиск по сотруднику или операции">
      <select id="employeeFilter"></select>
      <select id="operationFilter"></select>
      <select id="categoryFilter"></select>
    </section>

    <section class="views" aria-label="Режим отображения">
      <button class="view-button active" type="button" data-view="table">Таблица</button>
      <button class="view-button" type="button" data-view="employees">Сотрудники</button>
      <button class="view-button" type="button" data-view="operations">Операции</button>
      <button class="view-button" type="button" data-view="categories">Категории</button>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2 class="panel-title" id="panelTitle">Таблица</h2>
        <div class="count-note" id="rowCount"></div>
      </div>
      <div id="tableView" class="table-wrap"></div>
      <div id="cardsView" class="cards-grid hidden"></div>
    </section>
  </main>

  <script id="dashboardData" type="application/json">{embedded_json}</script>
  <script>
    const rawData = JSON.parse(document.getElementById("dashboardData").textContent);
    const columns = {{
      employee: "{COLUMN_EMPLOYEE}",
      operation: "{COLUMN_OPERATION}",
      clients: "{COLUMN_CLIENTS}",
      minTime: "{COLUMN_MIN_TIME}",
      maxTime: "{COLUMN_MAX_TIME}",
      avgTime: "{COLUMN_AVG_TIME}",
      category: "{COLUMN_CATEGORY}",
      speed: "{COLUMN_SPEED_INDEX}"
    }};

    const state = {{
      date: rawData.dates[rawData.dates.length - 1]?.date || "",
      view: "table",
      search: "",
      employee: "",
      operation: "",
      category: "",
      sortKey: columns.employee,
      sortDirection: "asc"
    }};

    const numberFormat = new Intl.NumberFormat("ru-RU");
    const fixedFormat = new Intl.NumberFormat("ru-RU", {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});

    document.getElementById("sourceNote").textContent = `Источник: ${{rawData.generatedFrom}}`;

    function init() {{
      renderDateTabs();
      bindControls();
      renderAll();
    }}

    function bindControls() {{
      document.getElementById("searchInput").addEventListener("input", (event) => {{
        state.search = event.target.value.trim().toLowerCase();
        renderMainView();
      }});

      document.getElementById("employeeFilter").addEventListener("change", (event) => {{
        state.employee = event.target.value;
        renderMainView();
      }});

      document.getElementById("operationFilter").addEventListener("change", (event) => {{
        state.operation = event.target.value;
        renderMainView();
      }});

      document.getElementById("categoryFilter").addEventListener("change", (event) => {{
        state.category = event.target.value;
        renderMainView();
      }});

      document.querySelectorAll(".view-button").forEach((button) => {{
        button.addEventListener("click", () => {{
          state.view = button.dataset.view;
          document.querySelectorAll(".view-button").forEach((item) => item.classList.remove("active"));
          button.classList.add("active");
          renderMainView();
        }});
      }});
    }}

    function renderDateTabs() {{
      const tabs = document.getElementById("dateTabs");
      tabs.innerHTML = "";
      rawData.dates.forEach((day) => {{
        const button = document.createElement("button");
        button.type = "button";
        button.className = `date-tab ${{day.date === state.date ? "active" : ""}}`;
        button.textContent = day.date;
        button.addEventListener("click", () => {{
          state.date = day.date;
          state.employee = "";
          state.operation = "";
          state.category = "";
          renderAll();
        }});
        tabs.appendChild(button);
      }});
    }}

    function renderAll() {{
      renderDateTabs();
      renderStats();
      renderFilters();
      renderMainView();
    }}

    function getCurrentDay() {{
      return rawData.dates.find((day) => day.date === state.date) || rawData.dates[0];
    }}

    function renderStats() {{
      const day = getCurrentDay();
      const stats = day.stats;
      const cards = [
        ["Клиентов", numberFormat.format(stats.totalClients)],
        ["Сотрудников", numberFormat.format(stats.employeeCount)],
        ["Типов операций", numberFormat.format(stats.operationCount)],
        ["Строк сводки", numberFormat.format(stats.rowCount)],
        ["Среднее время", `${{fixedFormat.format(stats.weightedAvgTime)}} сек`]
      ];

      document.getElementById("statsGrid").innerHTML = cards.map(([label, value]) => `
        <article class="stat-card">
          <div class="stat-label">${{escapeHtml(label)}}</div>
          <div class="stat-value">${{escapeHtml(value)}}</div>
        </article>
      `).join("");
    }}

    function renderFilters() {{
      const rows = getCurrentDay().rows;
      fillSelect("employeeFilter", "Все сотрудники", uniqueValues(rows, columns.employee), state.employee);
      fillSelect("operationFilter", "Все операции", uniqueValues(rows, columns.operation), state.operation);
      fillSelect("categoryFilter", "Все категории", uniqueValues(rows, columns.category), state.category);
      document.getElementById("searchInput").value = state.search;
    }}

    function fillSelect(id, label, values, selectedValue) {{
      const select = document.getElementById(id);
      select.innerHTML = `<option value="">${{escapeHtml(label)}}</option>` + values.map((value) => {{
        const selected = value === selectedValue ? " selected" : "";
        return `<option value="${{escapeHtml(value)}}"${{selected}}>${{escapeHtml(value)}}</option>`;
      }}).join("");
    }}

    function uniqueValues(rows, key) {{
      return [...new Set(rows.map((row) => String(row[key] ?? "")).filter(Boolean))].sort((a, b) => a.localeCompare(b, "ru"));
    }}

    function getFilteredRows() {{
      const rows = getCurrentDay().rows;
      return rows.filter((row) => {{
        const employee = String(row[columns.employee] ?? "");
        const operation = String(row[columns.operation] ?? "");
        const category = String(row[columns.category] ?? "");
        const haystack = `${{employee}} ${{operation}} ${{category}}`.toLowerCase();

        return (!state.search || haystack.includes(state.search))
          && (!state.employee || employee === state.employee)
          && (!state.operation || operation === state.operation)
          && (!state.category || category === state.category);
      }});
    }}

    function renderMainView() {{
      const rows = getFilteredRows();
      document.getElementById("rowCount").textContent = `${{numberFormat.format(rows.length)}} строк`;

      if (state.view === "table") {{
        document.getElementById("panelTitle").textContent = "Итоговая таблица";
        document.getElementById("tableView").classList.remove("hidden");
        document.getElementById("cardsView").classList.add("hidden");
        renderTable(rows);
        return;
      }}

      document.getElementById("tableView").classList.add("hidden");
      document.getElementById("cardsView").classList.remove("hidden");

      if (state.view === "employees") {{
        document.getElementById("panelTitle").textContent = "Сотрудники";
        renderMetricCards(groupByEmployee(rows), "employee");
      }} else if (state.view === "operations") {{
        document.getElementById("panelTitle").textContent = "Операции";
        renderMetricCards(groupByOperation(rows), "operation");
      }} else {{
        document.getElementById("panelTitle").textContent = "Категории";
        renderCategoryCards(rows);
      }}
    }}

    function renderTable(rows) {{
      const sorted = [...rows].sort((a, b) => compareValues(a[state.sortKey], b[state.sortKey], state.sortDirection));
      const headers = [
        columns.employee,
        columns.operation,
        columns.clients,
        columns.minTime,
        columns.maxTime,
        columns.avgTime,
        columns.category,
        columns.speed
      ];

      document.getElementById("tableView").innerHTML = `
        <table>
          <thead>
            <tr>
              ${{headers.map((header) => `<th class="${{isNumericColumn(header) ? "num" : ""}}" data-sort="${{escapeHtml(header)}}">${{escapeHtml(header)}}${{sortMark(header)}}</th>`).join("")}}
            </tr>
          </thead>
          <tbody>
            ${{sorted.map((row) => `
              <tr>
                <td>${{escapeHtml(row[columns.employee])}}</td>
                <td>${{escapeHtml(row[columns.operation])}}</td>
                <td class="num">${{numberFormat.format(row[columns.clients])}}</td>
                <td class="num">${{fixedFormat.format(row[columns.minTime])}}</td>
                <td class="num">${{fixedFormat.format(row[columns.maxTime])}}</td>
                <td class="num">${{fixedFormat.format(row[columns.avgTime])}}</td>
                <td>${{categoryBadge(row[columns.category])}}</td>
                <td class="num">${{fixedFormat.format(row[columns.speed] || 0)}}</td>
              </tr>
            `).join("")}}
          </tbody>
        </table>
      `;

      document.querySelectorAll("th[data-sort]").forEach((header) => {{
        header.addEventListener("click", () => {{
          const key = header.dataset.sort;
          if (state.sortKey === key) {{
            state.sortDirection = state.sortDirection === "asc" ? "desc" : "asc";
          }} else {{
            state.sortKey = key;
            state.sortDirection = isNumericColumn(key) ? "desc" : "asc";
          }}
          renderTable(getFilteredRows());
        }});
      }});
    }}

    function groupByEmployee(rows) {{
      return aggregateRows(rows, columns.employee);
    }}

    function groupByOperation(rows) {{
      return aggregateRows(rows, columns.operation);
    }}

    function aggregateRows(rows, key) {{
      const grouped = new Map();
      rows.forEach((row) => {{
        const title = row[key];
        const item = grouped.get(title) || {{ title, clients: 0, weightedTime: 0, rows: 0, speed: 0 }};
        const clients = Number(row[columns.clients]) || 0;
        item.clients += clients;
        item.weightedTime += (Number(row[columns.avgTime]) || 0) * clients;
        item.speed += Number(row[columns.speed]) || 0;
        item.rows += 1;
        grouped.set(title, item);
      }});

      return [...grouped.values()].map((item) => ({{
        title: item.title,
        clients: item.clients,
        avgTime: item.clients ? item.weightedTime / item.clients : 0,
        avgSpeed: item.rows ? item.speed / item.rows : 0,
        rows: item.rows
      }})).sort((a, b) => b.clients - a.clients);
    }}

    function renderMetricCards(items) {{
      const maxClients = Math.max(1, ...items.map((item) => item.clients));
      document.getElementById("cardsView").innerHTML = items.map((item) => `
        <article class="metric-card">
          <div class="metric-title">${{escapeHtml(item.title)}}</div>
          <div class="metric-row"><span>Клиентов</span><strong>${{numberFormat.format(item.clients)}}</strong></div>
          <div class="metric-row"><span>Среднее время</span><strong>${{fixedFormat.format(item.avgTime)}} сек</strong></div>
          <div class="metric-row"><span>Индекс скорости</span><strong>${{fixedFormat.format(item.avgSpeed)}}</strong></div>
          <div class="bar"><div class="bar-fill" style="width: ${{Math.round(item.clients / maxClients * 100)}}%"></div></div>
        </article>
      `).join("");
    }}

    function renderCategoryCards(rows) {{
      const totalRows = Math.max(1, rows.length);
      const categories = ["A", "B", "C"].map((category) => {{
        const categoryRows = rows.filter((row) => row[columns.category] === category);
        const clients = categoryRows.reduce((sum, row) => sum + (Number(row[columns.clients]) || 0), 0);
        return {{ category, rows: categoryRows.length, clients }};
      }});

      document.getElementById("cardsView").innerHTML = categories.map((item) => `
        <article class="metric-card">
          <div class="metric-title">${{categoryBadge(item.category)}} Категория ${{item.category}}</div>
          <div class="metric-row"><span>Строк сводки</span><strong>${{numberFormat.format(item.rows)}}</strong></div>
          <div class="metric-row"><span>Клиентов</span><strong>${{numberFormat.format(item.clients)}}</strong></div>
          <div class="bar"><div class="bar-fill" style="width: ${{Math.round(item.rows / totalRows * 100)}}%"></div></div>
        </article>
      `).join("");
    }}

    function compareValues(a, b, direction) {{
      const multiplier = direction === "asc" ? 1 : -1;
      if (typeof a === "number" && typeof b === "number") {{
        return (a - b) * multiplier;
      }}
      return String(a ?? "").localeCompare(String(b ?? ""), "ru", {{ numeric: true }}) * multiplier;
    }}

    function isNumericColumn(key) {{
      return [columns.clients, columns.minTime, columns.maxTime, columns.avgTime, columns.speed].includes(key);
    }}

    function sortMark(key) {{
      if (state.sortKey !== key) return "";
      return state.sortDirection === "asc" ? " ↑" : " ↓";
    }}

    function categoryBadge(category) {{
      const value = escapeHtml(String(category || ""));
      return `<span class="badge badge-${{value.toLowerCase()}}">${{value}}</span>`;
    }}

    function escapeHtml(value) {{
      return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
    }}

    init();
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
