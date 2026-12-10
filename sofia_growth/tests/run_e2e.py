#!/usr/bin/env python3
"""E2E-проверка цикла Growth Engine на синтетических данных.

Проверяемая цепочка:
    TREND → CONTENT → PUBLICATION → INSIGHTS → GROWTH MEMORY → NEXT CONTENT DECISION

Синтетические источники создаются во временном каталоге и там же остаются:
в `sofia_growth/data/` ничего не пишется, реальные данные не подменяются.
Ничего не публикуется и не отправляется в сеть.

    python3 sofia_growth/tests/run_e2e.py
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TOOLS = BASE / "tools"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_fixtures import build as build_fixtures  # noqa: E402

PASSED: list[str] = []
FAILED: list[str] = []


def check(stage: str, condition: bool, detail: str) -> None:
    (PASSED if condition else FAILED).append(f"{stage}: {detail}")
    print(f"  [{'PASS' if condition else 'FAIL'}] {stage} — {detail}")


def run(args: list[str], expect: tuple[int, ...] = (0,),
        env: dict | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run([sys.executable, *args], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", env=env)
    if result.returncode not in expect:
        print(result.stdout[-2000:], file=sys.stderr)
        print(result.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"FAIL: {' '.join(args[:2])} вернул {result.returncode}, ожидалось {expect}")
    return result


def plans_fingerprint() -> dict:
    """Содержимое plans/ репозитория: имя → хеш.

    Проверка по конкретному имени файла ничего не стоит: прогон пишет план на
    завтрашнюю дату, и такой файл в репозитории уже может лежать — тест его не
    заметит, а запись останется. Сравнивается весь каталог целиком.
    """
    folder = BASE / "plans"
    if not folder.exists():
        return {}
    # Время изменения входит в отпечаток: перезапись тем же содержимым — это всё
    # равно запись в репозиторий, и такой прогон не изолирован.
    return {path.name: (hashlib.sha256(path.read_bytes()).hexdigest(),
                        path.stat().st_mtime_ns)
            for path in sorted(folder.glob("*.md"))}


def main() -> int:
    plans_before = plans_fingerprint()
    with tempfile.TemporaryDirectory(prefix="sofia_e2e_") as tmp:
        work = Path(tmp)
        fixtures = work / "studio"
        snapshots = work / "followers_snapshots.json"
        memory = work / "growth_memory.json"

        print("\n=== 0. FAIL-CLOSED: нет источников ===")
        empty = work / "empty"
        empty.mkdir()
        result = run([str(TOOLS / "ingest_insights.py"), "--studio", str(empty),
                      "--out", str(snapshots)], expect=(2,))
        check("FAIL-CLOSED", "BLOCKED" in result.stdout, "без источников выдан BLOCKED")
        check("FAIL-CLOSED", not snapshots.exists(), "файл снимков не создан пустышкой")

        info = build_fixtures(fixtures)
        print(f"\n=== 1. TREND → CONTENT (радар без памяти) ===")
        result = run([str(TOOLS / "trend_radar.py"), "--json",
                      "--memory", str(work / "no_memory.json")], expect=(0, 2))
        prior = json.loads(result.stdout)
        check("TREND", len(prior["backlog"]) > 0, f"бэклог построен: {len(prior['backlog'])} позиций")
        check("TREND", all(item["evidence_label"] == "PREDICTED" for item in prior["backlog"]),
              "без данных всё помечено PREDICTED")
        prior_rank = [item["id"] for item in prior["backlog"]]
        md = run([str(TOOLS / "trend_radar.py"), "--top", "20",
                  "--memory", str(work / "no_memory.json")], expect=(0, 2)).stdout
        check("TREND", "поднимет `skip_rate`" not in md and "снизит `skip_rate`" in md,
              "гипотеза по skip rate ждёт снижения, а не роста (радар 07.12)")

        plan = next(BASE.glob("plans/CONTENT_PLAN_*.md"), None)
        check("CONTENT", plan is not None and plan.stat().st_size > 0,
              f"контент-план присутствует: {plan.name if plan else '—'}")

        print(f"\n=== 2. PUBLICATION → INSIGHTS (сбор реальных выгрузок) ===")
        result = run([str(TOOLS / "ingest_insights.py"), "--studio", str(fixtures),
                      "--out", str(snapshots), "--account", "SYNTHETIC_TEST"])
        payload = json.loads(snapshots.read_text(encoding="utf-8"))
        check("INSIGHTS", len(payload["sources"]) == 3, "прочитаны csv + jsonl + sqlite")
        check("INSIGHTS", len(payload["posts"]) == info["posts"],
              f"публикации склеены без дублей: {len(payload['posts'])} из {info['posts']} уникальных")
        check("INSIGHTS", payload["coverage"]["followers"]["status"] == "MEASURED",
              "account-level followers извлечены из Graph API структуры")
        check("PUBLICATION", all(p.get("trend_id") or p.get("format_id") for p in payload["posts"]),
              "lineage публикация→тренд сохранён")
        check("INSIGHTS", payload["coverage"]["retention"]["status"] == "NOT_MEASURED",
              "отсутствующая метрика осталась NOT_MEASURED, а не 0")
        check("INSIGHTS", all("retention" not in s for s in payload["snapshots"]),
              "отсутствующее поле не записано нулём")

        print(f"\n=== 3. INSIGHTS → GROWTH MEMORY ===")
        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(snapshots),
                      "--days", "30", "--summary", "--write-memory", str(memory)], expect=(0, 1))
        summary = result.stdout
        check("KPI", "FOLLOWERS BASELINE: 1325" in summary or "FOLLOWERS BASELINE: NOT_MEASURED" not in summary,
              "baseline посчитан из реальных снимков")
        check("KPI", "NOT MEASURED KPI: " in summary and "retention" in summary,
              "неизмеренные KPI перечислены отдельно")
        stored = json.loads(memory.read_text(encoding="utf-8"))
        verdicts = {entry["key"]: entry["verdict"] for entry in stored["entries"].values()}
        check("MEMORY", verdicts.get("fmt-flop-core") == "SCALE", "сильный формат записан как SCALE")
        check("MEMORY", verdicts.get("fmt-this-or-that") == "DROP", "слабый формат записан как DROP")
        check("MEMORY", stored["baseline"]["followers"] is not None, "baseline сохранён в памяти")

        print(f"\n=== 4. GROWTH MEMORY → NEXT CONTENT DECISION ===")
        result = run([str(TOOLS / "trend_radar.py"), "--json", "--memory", str(memory)], expect=(0, 2))
        informed = json.loads(result.stdout)
        informed_rank = [item["id"] for item in informed["backlog"]]
        check("DECISION", informed_rank != prior_rank, "порядок бэклога изменился после замеров")
        check("DECISION", informed_rank[0] == "fmt-flop-core",
              f"измеренный победитель поднят на первое место: {informed_rank[0]}")
        check("DECISION", informed_rank[-1] == "fmt-this-or-that",
              f"измеренный проигравший опущен вниз: {informed_rank[-1]}")
        measured_items = [i for i in informed["backlog"] if i["evidence_label"] == "REAL"]
        check("DECISION", len(measured_items) == 3, "метка REAL стоит только у измеренных форматов")
        check("DECISION", all(i["evidence_label"] == "PREDICTED"
                              for i in informed["backlog"] if i.get("measured") is None),
              "неизмеренные форматы остались PREDICTED")

        print(f"\n=== 5. NEXT DECISION → CONTENT PLAN ===")
        plan_blind = work / "plan_blind.md"
        plan_informed = work / "plan_informed.md"
        run([str(TOOLS / "plan_builder.py"), "--memory", str(work / "no_memory.json"),
             "--days", "14", "--start", "2026-09-16", "--out", str(plan_blind)])
        run([str(TOOLS / "plan_builder.py"), "--memory", str(memory),
             "--days", "14", "--start", "2026-09-16", "--out", str(plan_informed)])
        blind_text = plan_blind.read_text(encoding="utf-8")
        informed_text = plan_informed.read_text(encoding="utf-8")
        check("PLAN", "REAL · SCALE" not in blind_text,
              "без замеров план целиком PREDICTED")
        check("PLAN", "REAL · SCALE" in informed_text,
              "после замеров подтверждённый формат помечен REAL")
        check("PLAN", "Исключено по данным" in informed_text
              and "this-or-that" in informed_text.split("Исключено по данным")[1],
              "формат с вердиктом DROP исключён из слотов с указанием причины")
        slots = informed_text.split("## Гипотезы")[0]
        check("PLAN", "this-or-that" not in slots, "DROP-формат не попал ни в один слот")
        check("PLAN", "1325 подписчиков" in informed_text,
              "baseline из памяти подставлен в критерии плана")

        print(f"\n=== 6. Полный цикл одной командой ===")
        cycle_snapshots = work / "cycle_snapshots.json"
        cycle_memory = work / "cycle_memory.json"
        cycle_plan = work / "cycle_plan.md"
        result = run([str(TOOLS / "growth_cycle.py"), "--studio", str(fixtures),
                      "--snapshots", str(cycle_snapshots), "--memory", str(cycle_memory),
                      "--plan-out", str(cycle_plan), "--account", "SYNTHETIC_TEST",
                      "--blocker-history", str(work / "cycle_blockers.json")], expect=(0, 1))
        check("CYCLE", result.stdout.count("[OK]") == 5, "все 5 стадий цикла прошли")
        check("CYCLE", "FOLLOWERS BASELINE: 1325" in result.stdout,
              "отчёт владельцу содержит реальный baseline")
        check("CYCLE", cycle_plan.exists() and cycle_plan.stat().st_size > 0,
              "план создан автоматически")

        print(f"\n=== 7. Цикл без данных остаётся честным ===")
        result = run([str(TOOLS / "growth_cycle.py"), "--snapshots", work / "absent.json",
                      "--memory", work / "absent_memory.json",
                      "--plan-out", str(work / "plan_nodata.md"),
                      "--blocker-history", str(work / "nodata_blockers.json")], expect=(0, 1))
        check("NO-DATA", "[BLOCKED] KPI" in result.stdout, "стадия KPI честно помечена BLOCKED")
        check("NO-DATA", "ОТЧЁТ НЕ ПОСТРОЕН" in result.stdout
              and "снимков с метриками нет" in result.stdout,
              "без данных печатается причина, а не придуманный блок метрик")
        check("NO-DATA", "SENDS PER REACH" not in result.stdout,
              "несуществующие KPI не выводятся вовсе: отсутствие данных не имитируется отчётом")

        print(f"\n=== 8. Теневой контур не выдаётся за реальные метрики ===")
        shadow_dir = work / "evidence" / "learning_shadow" / "analytics"
        build_fixtures(shadow_dir)
        shadow_snapshots = work / "shadow_snapshots.json"
        shadow_memory = work / "shadow_memory.json"
        result = run([str(TOOLS / "ingest_insights.py"), "--studio", str(shadow_dir),
                      "--out", str(shadow_snapshots)], expect=(3,))
        check("SHADOW", "ВНИМАНИЕ" in result.stdout and "SHADOW" in result.stdout,
              "теневой источник распознан по пути и помечен")
        shadow_payload = json.loads(shadow_snapshots.read_text(encoding="utf-8"))
        check("SHADOW", shadow_payload["evidence_label"] == "SHADOW",
              "снимок помечен SHADOW, а не REAL")

        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(shadow_snapshots),
                      "--days", "30", "--summary", "--write-memory", str(shadow_memory)],
                     expect=(0, 1))
        check("SHADOW", "EVIDENCE: SHADOW" in result.stdout,
              "отчёт владельцу открывается меткой EVIDENCE: SHADOW")
        check("SHADOW", "GROWTH LOOP: PARTIAL" in result.stdout,
              "цикл на теневых данных не объявляется VERIFIED")
        check("SHADOW", "REAL DATA SOURCE:\n  [SHADOW]" in result.stdout,
              "источник в отчёте помечен как теневой")

        result = run([str(TOOLS / "trend_radar.py"), "--json", "--memory", str(shadow_memory)],
                     expect=(0, 2))
        shadow_backlog = json.loads(result.stdout)["backlog"]
        check("SHADOW", all(item["evidence_label"] != "REAL" for item in shadow_backlog),
              "теневые замеры не дают метку REAL в бэклоге")
        shadow_rank = [item["id"] for item in shadow_backlog]
        check("SHADOW", shadow_rank == prior_rank,
              "порядок бэклога не изменился: теневые данные не двигают приоритет")

        shadow_plan = work / "shadow_plan.md"
        run([str(TOOLS / "plan_builder.py"), "--memory", str(shadow_memory),
             "--days", "14", "--start", "2026-09-16", "--out", str(shadow_plan)])
        shadow_text = shadow_plan.read_text(encoding="utf-8")
        check("SHADOW", "REAL · SCALE" not in shadow_text,
              "теневой вердикт не попал в план как подтверждённый")
        check("SHADOW", "Теневые замеры (на план не влияют)" in shadow_text,
              "план явно перечисляет теневые замеры отдельным разделом")
        check("SHADOW", "1325 подписчиков" not in shadow_text,
              "теневой baseline не выдаётся за реальный")

        print(f"\n=== 9. Lineage публикатора и доказательства публикации ===")
        import csv as csv_module
        import sqlite3
        queue = work / "queue" / "content_queue.db"
        queue.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(queue)
        connection.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                           "published_at TEXT, permalink TEXT, type TEXT, status TEXT, "
                           "instagram_media_id TEXT)")
        connection.executemany("INSERT INTO content_items VALUES (?,?,?,?,?,?,?)", [
            (1, "2026-09-01", "2026-09-02", "https://example.invalid/p/AAA", "REELS",
             "published", "17874771153567012"),
            (2, "2026-09-03", None, None, "REELS", "rendered", None)])
        connection.execute("CREATE TABLE publish_attempt_journal (id INTEGER, created_at TEXT, "
                           "status TEXT, remote_post_id TEXT)")
        connection.executemany("INSERT INTO publish_attempt_journal VALUES (?,?,?,?)",
                               [(1, "2026-09-02", "succeeded", "17874771153567012"),
                                (2, "2026-09-03", "failed", None)])
        connection.commit()
        connection.close()

        queue_out = work / "queue_snapshots.json"
        run([str(TOOLS / "ingest_insights.py"), "--source", str(queue), "--out", str(queue_out)])
        queue_payload = json.loads(queue_out.read_text(encoding="utf-8"))
        ids = [post.get("media_id") for post in queue_payload["posts"]]
        check("LINEAGE", ids == ["17874771153567012"],
              "таблица публикаций без метрик даёт lineage по реальному media_id")
        check("LINEAGE", all(not key.startswith("_") for post in queue_payload["posts"]
                             for key in post),
              "служебные поля не утекают в выходной файл")

        result = run([str(TOOLS / "publish_evidence.py"), "--source", str(queue)], expect=(0,))
        check("PUBLISH", "REAL_PUBLISH_CONFIRMED" in result.stdout,
              "подтверждённая удалённая публикация распознана")

        empty_queue = work / "queue" / "empty_queue.db"
        connection = sqlite3.connect(empty_queue)
        connection.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                           "published_at TEXT, permalink TEXT, status TEXT, "
                           "instagram_media_id TEXT)")
        connection.execute("INSERT INTO content_items VALUES (1,'2026-09-01',NULL,NULL,"
                           "'blocked_by_gate',NULL)")
        connection.commit()
        connection.close()
        result = run([str(TOOLS / "publish_evidence.py"), "--source", str(empty_queue)], expect=(1,))
        check("PUBLISH", "PUBLISH EVIDENCE: NOT_MEASURED" in result.stdout,
              "без удалённых публикаций вердикт NOT_MEASURED, а не ноль публикаций")

        print(f"\n=== 10. Подлинность выгрузки решается сверкой ID, а не путём ===")
        vroot = work / "verify"
        vshadow = vroot / "evidence" / "learning_shadow" / "analytics"
        vshadow.mkdir(parents=True)
        real_ids = [f"178747711535670{i:02d}" for i in range(12)]
        vdb = vroot / "queue" / "content_queue.db"
        vdb.parent.mkdir(parents=True)
        connection = sqlite3.connect(vdb)
        connection.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                           "published_at TEXT, permalink TEXT, type TEXT, status TEXT, "
                           "instagram_media_id TEXT)")
        connection.executemany("INSERT INTO content_items VALUES (?,?,?,?,?,?,?)", [
            (i, "2026-09-01", f"2026-09-{i + 1:02d}", f"https://example.invalid/p/{i}",
             "REELS", "published", media) for i, media in enumerate(real_ids)])
        connection.commit()
        connection.close()

        genuine = vshadow / "post_insights.csv"
        with genuine.open("w", encoding="utf-8", newline="") as handle:
            writer = csv_module.DictWriter(handle, fieldnames=[
                "id", "media_type", "timestamp", "permalink", "reach", "saved", "shares"])
            writer.writeheader()
            for index, media in enumerate(real_ids):
                writer.writerow({"id": media, "media_type": "REELS",
                                 "timestamp": f"2026-09-{index + 1:02d}T04:30:46+0000",
                                 "permalink": f"https://example.invalid/p/{index}",
                                 "reach": 800 + index * 10, "saved": 9 + index,
                                 "shares": 12 + index})
        forged = vshadow / "fake_insights.csv"
        with forged.open("w", encoding="utf-8", newline="") as handle:
            writer = csv_module.DictWriter(handle, fieldnames=["id", "timestamp", "reach", "shares"])
            writer.writeheader()
            for index in range(10):
                writer.writerow({"id": f"9999{index:03d}",
                                 "timestamp": f"2026-09-{index + 1:02d}", "reach": 100, "shares": 1})

        result = run([str(TOOLS / "verify_insights.py"), "--studio", str(vroot)], expect=(0, 1))
        genuine_block = result.stdout.split("post_insights.csv")[1].split("fake_insights.csv")[0]
        check("VERIFY", "ID_MATCH_CONFIRMED" in genuine_block,
              "выгрузка с реальными media_id подтверждена сверкой, несмотря на путь shadow")
        forged_block = result.stdout.split("fake_insights.csv")[1]
        check("VERIFY", "NO_MATCH" in forged_block,
              "выгрузка с выдуманными id не проходит сверку")

        vout = work / "verified_snapshots.json"
        result = run([str(TOOLS / "ingest_insights.py"), "--source", str(genuine),
                      "--out", str(vout)], expect=(3,))
        check("TRUST", json.loads(vout.read_text(encoding="utf-8"))["evidence_label"] == "SHADOW",
              "без явного доверия файл остаётся SHADOW")
        result = run([str(TOOLS / "ingest_insights.py"), "--source", str(genuine),
                      "--out", str(vout), "--trust", str(genuine)], expect=(0,))
        verified = json.loads(vout.read_text(encoding="utf-8"))
        check("TRUST", verified["evidence_label"] == "REAL" and verified["trusted_overrides"],
              "явное доверие переводит проверенный файл в REAL и фиксирует это в файле")

        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(vout),
                      "--days", "30", "--summary"], expect=(0, 1))
        check("SHARES", "SENDS PER REACH: NOT_MEASURED" not in result.stdout,
              "sends per reach считается из поля shares, как его отдаёт Graph API")

        # Автосверка без ручного --trust: журнал и выгрузка лежат в одном дереве.
        auto_out = work / "auto_snapshots.json"
        result = run([str(TOOLS / "ingest_insights.py"), "--studio", str(vroot),
                      "--out", str(auto_out)], expect=(3,))
        auto_payload = json.loads(auto_out.read_text(encoding="utf-8"))
        check("AUTO", "подтверждена сверкой media_id" in result.stdout,
              "подлинная выгрузка признана реальной автоматически, без --trust")
        check("AUTO", any("post_insights.csv" in path
                          for path in auto_payload["auto_verified_sources"]),
              "факт автосверки зафиксирован в выходном файле")
        genuine_label = [source["evidence_label"] for source in auto_payload["sources"]
                         if source["path"].endswith("post_insights.csv")]
        check("AUTO", genuine_label == ["REAL"] and auto_payload["evidence_label"] == "MIXED",
              "подтверждённый файл REAL, но общая доказательность MIXED из-за подделки рядом")
        forged_labels = [source["evidence_label"] for source in auto_payload["sources"]
                         if "fake_insights" in source["path"]]
        check("AUTO", forged_labels == ["SHADOW"],
              "подделка в том же дереве осталась SHADOW: сверка не выдаёт индульгенцию всему каталогу")

        no_auto = work / "no_auto.json"
        run([str(TOOLS / "ingest_insights.py"), "--studio", str(vroot), "--out", str(no_auto),
             "--no-auto-verify"], expect=(3,))
        check("AUTO", json.loads(no_auto.read_text(encoding="utf-8"))["evidence_label"] != "REAL",
              "--no-auto-verify возвращает строгое поведение по маркерам пути")

        print(f"\n=== 11. Отчёт не теряется и сбой не выдаётся за отсутствие данных ===")
        import os
        narrow = dict(os.environ)
        narrow["PYTHONIOENCODING"] = "cp1251"
        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(snapshots),
                      "--days", "30", "--summary"], expect=(0, 1), env=narrow)
        check("ENCODING", "FOLLOWERS BASELINE" in result.stdout,
              "отчёт доходит целиком даже при узкой кодировке вывода (cp1251)")
        check("ENCODING", "PROFILE" in result.stdout and "CONVERSION" in result.stdout,
              "строка с символом → не обрывает вывод")

        broken = work / "broken_snapshots.json"
        broken.write_text("{ это не json", encoding="utf-8")
        result = run([str(TOOLS / "growth_cycle.py"), "--snapshots", str(broken),
                      "--memory", str(work / "broken_memory.json"),
                      "--plan-out", str(work / "broken_plan.md"),
                      "--blocker-history", str(work / "broken_blockers.json")], expect=(2,))
        check("HONESTY", "[FAILED] KPI" in result.stdout,
              "упавший расчёт помечается FAILED, а не OK")
        check("HONESTY", "ОТЧЁТ НЕ ПОСТРОЕН" in result.stdout,
              "вместо отчёта печатается причина сбоя")
        check("HONESTY", "FOLLOWERS BASELINE: NOT_MEASURED" not in result.stdout,
              "сбой расчёта не выдаётся за NOT_MEASURED")

        print(f"\n=== 12. Копия очереди как анкер и ширина окна ===")
        croot = work / "corroborate"
        cev = croot / "evidence"
        old_ids = [f"1812711411477{i:04d}" for i in range(20)]
        new_ids = old_ids + [f"1812799999477{i:04d}" for i in range(6)]

        def make_journal(path, media_ids):
            path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                         "published_at TEXT, permalink TEXT, type TEXT, status TEXT, "
                         "instagram_media_id TEXT)")
            conn.executemany("INSERT INTO content_items VALUES (?,?,?,?,?,?,?)", [
                (i, "2026-07-01", f"2026-08-{(i % 28) + 1:02d}",
                 f"https://example.invalid/p/{media}", "REELS", "published", media)
                for i, media in enumerate(media_ids)])
            conn.commit()
            conn.close()

        make_journal(cev / "restore_drill" / "00_content_queue.db", old_ids)
        make_journal(cev / "learning_shadow" / "content_queue.db", new_ids)
        canalytics = cev / "learning_shadow" / "analytics"
        canalytics.mkdir(parents=True, exist_ok=True)
        # Выгрузка описывает поздние публикации: со старым журналом совпало бы <50%.
        late_ids = new_ids[16:]
        with (canalytics / "post_insights.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv_module.DictWriter(handle, fieldnames=[
                "id", "media_type", "timestamp", "permalink", "reach", "saved", "shares"])
            writer.writeheader()
            for index, media in enumerate(late_ids):
                writer.writerow({"id": media, "media_type": "REELS",
                                 "timestamp": f"2026-08-{(index % 28) + 1:02d}T04:30:46+0000",
                                 "permalink": f"https://example.invalid/p/{media}",
                                 "reach": 1100 + index * 15, "saved": 14 + index,
                                 "shares": 21 + index})

        cout = work / "corroborated.json"
        result = run([str(TOOLS / "ingest_insights.py"), "--studio", str(croot),
                      "--out", str(cout)], expect=(0,))
        check("CORROBORATE", "подтверждён как копия реальной очереди" in result.stdout,
              "свежая копия очереди с теневым маркером признана копией, а не симуляцией")
        corroborated = json.loads(cout.read_text(encoding="utf-8"))
        check("CORROBORATE", corroborated["evidence_label"] == "REAL",
              "выгрузка поздних публикаций подтверждена через расширенный анкер")

        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(snapshots),
                      "--days", "2", "--summary"], expect=(0, 1))
        check("WINDOW", "DATA SPAN:" in result.stdout and "WINDOW:" in result.stdout,
              "отчёт показывает диапазон данных и наполненность окна")
        check("WINDOW", "выводы по нему делать нельзя" in result.stdout,
              "узкое окно помечается как непригодное для выводов")
        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(snapshots),
                      "--days", "0", "--summary"], expect=(0, 1))
        check("WINDOW", "весь диапазон" in result.stdout,
              "--days 0 считает по всему доступному диапазону")

        print(f"\n=== 13. Мизерный объём не выдаётся за показатель ===")
        tiny_dir = work / "tiny"
        tiny_dir.mkdir()
        tiny_csv = tiny_dir / "post_insights.csv"
        with tiny_csv.open("w", encoding="utf-8", newline="") as handle:
            writer = csv_module.DictWriter(handle, fieldnames=[
                "id", "media_type", "media_product_type", "timestamp", "permalink",
                "reach", "saved", "shares"])
            writer.writeheader()
            for index in range(30):
                writer.writerow({"id": f"1787477115356{index:04d}", "media_type": "IMAGE",
                                 "media_product_type": "FEED",
                                 "timestamp": f"2026-08-{(index % 28) + 1:02d}T04:30:46+0000",
                                 "permalink": f"https://example.invalid/p/{index}",
                                 "reach": 49, "saved": 1 if index == 3 else 0,
                                 "shares": 1 if index == 12 else 0})
        tiny_out = work / "tiny_snapshots.json"
        run([str(TOOLS / "ingest_insights.py"), "--source", str(tiny_csv),
             "--out", str(tiny_out)], expect=(0,))
        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(tiny_out),
                      "--days", "0", "--summary"], expect=(0, 1))
        check("VOLUME", "LOW_VOLUME" in result.stdout,
              "доля при единичных событиях помечается как недостоверная")
        check("VOLUME", "REACH PER POST: 49" in result.stdout,
              "охват на публикацию выведен как ключевой индикатор дистрибуции")
        check("VOLUME", "нулевой дистрибуции" in result.stdout,
              "узкое место названо как дистрибуция, а не как качество хуков")
        check("VOLUME", "Ни одной публикации в формате Reels" in result.stdout
              and "IMAGE/FEED" in result.stdout,
              "отсутствие Reels названо прямо, с разбивкой по типу контента")
        check("VOLUME", "Лучший пост" not in result.stdout,
              "ранжирование публикаций не предлагается при отсутствии событий")

        print(f"\n=== 14. Воронка публикаций: где умирает контент ===")
        funnel_db = work / "funnel" / "content_queue.db"
        funnel_db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(funnel_db)
        conn.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                     "published_at TEXT, type TEXT, status TEXT, error_message TEXT)")
        plan = [("IMAGE", "published", 12), ("IMAGE", "review", 8),
                ("REELS", "review_needed", 9), ("REELS", "rejected", 4),
                ("REELS", "approved", 5), ("REELS", "failed", 2)]
        seeded, index = [], 0
        for kind, status, count in plan:
            for _ in range(count):
                index += 1
                seeded.append((index, "2026-07-01",
                               "2026-08-15" if status == "published" else None, kind, status,
                               "video gate: face drift 0.62 < 0.70"
                               if status in ("rejected", "failed") else None))
        conn.executemany("INSERT INTO content_items VALUES (?,?,?,?,?,?)", seeded)
        conn.commit()
        conn.close()

        result = run([str(TOOLS / "publish_funnel.py"), "--source", str(funnel_db)], expect=(1,))
        check("FUNNEL", "REELS: всего 20, опубликовано 0" in result.stdout,
              "по типу контента видно, что ни один Reel не опубликован")
        check("FUNNEL", "ГОТОВО, НО НЕ ОПУБЛИКОВАНО: 5" in result.stdout,
              "одобренный, но неопубликованный контент выделен как резерв охвата")
        check("FUNNEL", "video gate: face drift" in result.stdout,
              "повторяющаяся причина отбраковки названа дословно")
        check("FUNNEL", "опубликовано 12" in result.stdout,
              "по типу, который публикуется, показан фактический выход")

        print(f"\n=== 15. Диагностика блокеров публикации ===")
        doctor_db = work / "doctor" / "content_queue.db"
        doctor_db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(doctor_db)
        conn.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                     "status TEXT, error_message TEXT)")
        seeded, index = [], 0
        for _ in range(12):
            index += 1
            seeded.append((index, "2026-09-01", "review",
                           "bridge: no_caption_passed_guard_semantic_editorial_worldclass"))
        for _ in range(5):
            index += 1
            seeded.append((index, "2026-09-01", "review",
                           "approval demoted to review: gate_failed:world_class_gate; "
                           "evidence_missing:caption_guard; evidence_missing:duplicate"))
        conn.executemany("INSERT INTO content_items VALUES (?,?,?,?)", seeded)
        conn.commit()
        conn.close()

        result = run([str(TOOLS / "publish_doctor.py"), "--studio", str(doctor_db.parent)],
                     expect=(1,))
        check("DOCTOR", "evidence_missing:caption_guard" in result.stdout
              and "world_class_gate" in result.stdout,
              "названы конкретный гейт и недостающие доказательства")
        check("DOCTOR", "не качество текста" in result.stdout,
              "различены дефект передачи доказательств и качество подписи")

        # Формат медиа: файл с отклонением от поддерживаемых соотношений.
        import struct as struct_module
        import zlib as zlib_module
        media_dir = work / "media"
        media_dir.mkdir()

        def write_png(path, width, height):
            def chunk(tag, payload):
                return (struct_module.pack(">I", len(payload)) + tag + payload
                        + struct_module.pack(">I", zlib_module.crc32(tag + payload) & 0xffffffff))
            header = struct_module.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
            path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                             + chunk(b"IDAT", zlib_module.compress(b"\x00" * 16))
                             + chunk(b"IEND", b""))

        write_png(media_dir / "ok.png", 1080, 1350)
        write_png(media_dir / "drift.png", 1080, 1220)
        result = run([str(TOOLS / "publish_doctor.py"), "--media-dir", str(media_dir)], expect=(1,))
        check("DOCTOR", "drift.png" in result.stdout and "ok.png" not in result.stdout,
              "нарушитель соотношения найден, корректный файл не помечен")
        check("DOCTOR", "1080×1350" in result.stdout,
              "названы целевые размеры под ближайшее поддерживаемое соотношение")

        result = run([str(TOOLS / "publish_doctor.py"),
                      "--media-url", "http://example.invalid/media.mp4"], expect=(1,))
        check("DOCTOR", "только HTTPS" in result.stdout,
              "не-HTTPS источник отклоняется до сетевого вызова")

        result = run([str(TOOLS / "publish_doctor.py"),
                      "--media-url", "https://<домен>/<файл>.mp4"], expect=(1,))
        check("DOCTOR", "это шаблон, а не адрес" in result.stdout,
              "незаполненный шаблон URL распознаётся как шаблон, а не сетевая ошибка")

        # Служебные артефакты рендера не должны попадать в нарушители.
        write_png(media_dir / "mouth_movement_contact_sheet.jpg", 880, 396)
        result = run([str(TOOLS / "publish_doctor.py"), "--media-dir", str(media_dir)], expect=(1,))
        check("DOCTOR", "пропущено служебных артефактов" in result.stdout
              and "mouth_movement_contact_sheet" not in result.stdout,
              "контактные листы и превью исключены из проверки формата")

        # Низкое разрешение видео — отдельная причина отбраковки. ffprobe в
        # окружении может отсутствовать, поэтому измеритель подменяется, а
        # проверяется именно логика порога и рекомендации.
        import contextlib
        import io
        sys.path.insert(0, str(TOOLS))
        import publish_doctor  # noqa: E402

        video_dir = work / "video_check"
        video_dir.mkdir()
        (video_dir / "sofia_reel_low.mp4").write_bytes(b"\x00" * 64)
        original = publish_doctor.video_size
        publish_doctor.video_size = lambda path: (480, 832)
        buffer = io.StringIO()
        try:
            with contextlib.redirect_stdout(buffer):
                publish_doctor.analyse_media_format(video_dir)
        finally:
            publish_doctor.video_size = original
        report = buffer.getvalue()
        check("DOCTOR", "ниже минимума 540" in report,
              "видео шириной 480 помечено как ниже минимального разрешения")
        check("DOCTOR", "1080×1920" in report,
              "целевой рендер закрывает и соотношение, и разрешение сразу")

        print(f"\n=== 16. Трекер блокеров: сдвиг виден между прогонами ===")
        bl_studio = work / "blockers" / "studio"
        bl_studio.mkdir(parents=True)
        bl_history = work / "blocker_history.json"
        bl_media = work / "blockers" / "media"
        bl_media.mkdir(parents=True)

        def seed_queue(path, plan, evidence_rows):
            if path.exists():
                path.unlink()
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                         "type TEXT, status TEXT, error_message TEXT)")
            seeded, index = [], 0
            for kind, status, count in plan:
                for _ in range(count):
                    index += 1
                    seeded.append((index, "2026-09-01", kind, status, None))
            for _ in range(evidence_rows):
                index += 1
                seeded.append((index, "2026-09-01", "story", "review",
                               "approval demoted to review: gate_failed:world_class_gate; "
                               "evidence_missing:caption_guard; evidence_missing:duplicate; "
                               "evidence_missing:identity; evidence_missing:nsfw; "
                               "evidence_missing:realism"))
            conn.executemany("INSERT INTO content_items VALUES (?,?,?,?,?)", seeded)
            conn.commit()
            conn.close()

        queue_path = bl_studio / "content_queue.db"
        seed_queue(queue_path, [("story", "published", 8), ("reel", "review_needed", 9)], 6)
        write_png(bl_media / "sofia_reel_low.png", 480, 832)

        result = run([str(TOOLS / "blocker_status.py"), "--studio", str(bl_studio),
                      "--media-dir", str(bl_media), "--history", str(bl_history)], expect=(1,))
        check("BLOCKERS", "ВЕРДИКТ: BLOCKED" in result.stdout,
              "открытые блокеры дают вердикт BLOCKED")
        check("BLOCKERS", "опубликовано 0" in result.stdout,
              "неопубликованные Reels названы как блокер нефолловерского охвата")
        check("BLOCKERS", "Первый снимок" in result.stdout,
              "первый прогон честно говорит, что сравнивать не с чем")

        # Починка: Reels пошли, формат исправлен, разжалований меньше.
        seed_queue(queue_path, [("story", "published", 8), ("reel", "published", 5),
                                ("reel", "review_needed", 4)], 1)
        (bl_media / "sofia_reel_low.png").unlink()
        write_png(bl_media / "sofia_reel_ok.png", 1080, 1350)
        result = run([str(TOOLS / "blocker_status.py"), "--studio", str(bl_studio),
                      "--media-dir", str(bl_media), "--history", str(bl_history)], expect=(0, 1))
        check("BLOCKERS", "(+5)" in result.stdout,
              "прирост опубликованных Reels показан как дельта к прошлому снимку")
        check("BLOCKERS", "Сравнение с" in result.stdout,
              "второй прогон сравнивается с сохранённым снимком")
        history = json.loads(bl_history.read_text(encoding="utf-8"))
        check("BLOCKERS", len(history["snapshots"]) == 2,
              "история накапливает снимки для отслеживания динамики")

        # Живая очередь вне студии (как у OpenClaw): путь берётся из config студии,
        # копия в evidence не читается, причины отбраковки Reels названы.
        live_queue = work / "blockers" / "openclaw" / "content_queue.db"
        live_queue.parent.mkdir(parents=True)
        conn = sqlite3.connect(live_queue)
        conn.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                     "type TEXT, status TEXT, error_message TEXT)")
        live_rows = [(1, "2026-12-01", "reel", "published", None),
                     (2, "2026-12-01", "reel", "published", None),
                     (3, "2026-12-02", "reel", "rejected",
                      "perceptual REJECT: Sleepwear (silk wrap robe with deep V) worn throughout"),
                     (4, "2026-12-03", "reel", "rejected",
                      "perceptual REJECT: green silk robe, brand safety"),
                     (5, "2026-12-04", "reel", "rejected",
                      "perceptual REJECT: Flicker and luma pumping around 9.1-11.0s"),
                     (6, "2026-12-04", "reel", "rejected",
                      "superseded by perceptual repair round 1 -> item 5"),
                     (7, "2026-12-05", "reel", "review",
                      "bridge: no_caption_passed_guard_semantic_editorial_worldclass"),
                     (8, "2026-12-05", "story", "published", None)]
        conn.executemany("INSERT INTO content_items VALUES (?,?,?,?,?)", live_rows)
        conn.commit()
        conn.close()
        (bl_studio / "config").mkdir()
        (bl_studio / "config" / "company_org.json").write_text(
            json.dumps({"queue_db": str(live_queue)}), encoding="utf-8")
        result = run([str(TOOLS / "blocker_status.py"), "--studio", str(bl_studio),
                      "--history", str(bl_history), "--no-write"], expect=(1,))
        check("BLOCKERS", "живая очередь" in result.stdout and str(live_queue) in result.stdout,
              "живая очередь вне студии найдена по config студии")
        check("BLOCKERS", any(line.split()[:3] == ["Reels", "опубликовано", "2"]
                              for line in result.stdout.splitlines()),
              "цифры взяты из живой очереди, а не из копии в студии")
        check("BLOCKERS", "WARDROBE" in result.stdout and "FLICKER" in result.stdout
              and "CAPTION" in result.stdout,
              "причины отбраковки Reels разложены по категориям")
        check("BLOCKERS", "REELS-РЕВЬЮ: рендер работает" in result.stdout
              and "гардероб" in result.stdout,
              "вердикт называет главную причину, а не «рендер заблокирован»")
        result = run([str(TOOLS / "blocker_status.py"), "--queue", str(live_queue),
                      "--history", str(bl_history), "--no-write"], expect=(1,))
        check("BLOCKERS", "REELS-РЕВЬЮ" in result.stdout,
              "--queue работает без --studio")

        print(f"\n=== 16b. Трекер: Golden LTX и передачи GPU между студиями ===")
        gg_root = work / "golden_gpu"
        gg_studio = gg_root / "studio"
        stop_dir = gg_studio / "improvement_engine" / "sandbox" / "ltx25_engine"
        stop_dir.mkdir(parents=True)
        gg_run = gg_root / "golden_run" / ("a7a03ebc" + "0" * 56)
        gg_run.mkdir(parents=True)
        # Формы файлов сняты с реальных: checkpoint.json, result_<этап>.json,
        # STOPPED_BY_HOST_EVENT.json (schema ltx25-engine-host-stop.v2).
        (gg_run / "checkpoint.json").write_text(json.dumps({
            "schema": "sofia.reel-product-checkpoint.v1",
            "anchors": {"1": {"path": "x.png"}}, "clips": {},
            "narration": {"voice_590d353f": {"path": "v.wav"}}}), encoding="utf-8")
        (gg_run / "run_claim.json").write_text(json.dumps(
            {"pid": 1, "run_id": gg_run.name}), encoding="utf-8")
        (gg_run / "result_Photo.json").write_text(json.dumps(
            {"status": "PASS", "reason": None}), encoding="utf-8")
        (gg_run / "result_LTX_Segments.json").write_text(json.dumps(
            {"status": "BLOCKED", "outputs": [], "reason": "vram_watchdog: 31.1 GB > 28500 MiB"}),
            encoding="utf-8")
        stop_file = stop_dir / "STOPPED_BY_HOST_EVENT.json"
        stop_file.write_text(json.dumps({
            "schema": "sofia.ltx25-engine-host-stop.v2", "at": "2026-12-09T12:54:09+02:00",
            "event_record": 141839, "stop": None,
            "clear": "owner only: rename this file after the event is reviewed"}), encoding="utf-8")

        # Квитанции LiveLease и журнал смен владельца — как в logs/ SofiaLiveStudio.
        live = gg_root / "SofiaLiveStudio"
        (live / "logs").mkdir(parents=True)
        now = dt.datetime.now().replace(microsecond=0)
        def at(minutes_ago):
            return (now - dt.timedelta(minutes=minutes_ago)).isoformat()
        def snap(minutes_ago, **kw):
            base = {"at": at(minutes_ago), "can_run": True, "golden_pending": False,
                    "golden_pids": [], "live_reel_runs": [], "reservation": None}
            base.update(kw)
            return base
        receipts = [
            {"event": "denied", "owner": "sofia_live_studio:llm_bench",
             "why": "production has priority: company_tick.lock present (production tick)",
             "snapshot": snap(300)},
            {"event": "acquired", "owner": "sofia_live_studio:handover_test", "hold_s": 3.0,
             "snapshot": snap(120, reservation={"owner": "sofia_live_studio:handover_test"})},
            {"event": "released", "owner": "sofia_live_studio:handover_test",
             "why": "hold time over", "held_s": 5.2, "snapshot": snap(119)},
            {"event": "acquired", "owner": "sofia_live_studio:show30", "hold_s": 1800,
             "snapshot": snap(60, golden_pending=True,
                              render_lock={"owner": "sofia_live_studio:show30"})},
            {"event": "yield", "owner": "sofia_live_studio:show30", "why": "Golden resume pending",
             "snapshot": snap(59)},
            {"event": "released", "owner": "sofia_live_studio:show30",
             "why": "Golden resume pending", "snapshot": snap(59)},
            # Старше окна: не считается.
            {"event": "acquired", "owner": "sofia_live_studio:old", "snapshot": snap(60 * 48, golden_pids=[1])},
            {"event": "released", "owner": "sofia_live_studio:old", "snapshot": snap(60 * 48 - 1)},
        ]
        (live / "logs" / "gpu_receipts.jsonl").write_text(
            "\n".join(json.dumps(r) for r in receipts) + "\n{\"event\": \"acq", encoding="utf-8")
        transitions = [
            {"at": at(200), "lock": {"owner": "sofia_production_photo"}, "reservation": None},
            {"at": at(190), "lock": None, "reservation": None},
            {"at": at(120), "lock": {"owner": "sofia_live_studio:handover_test"},
             "reservation": {"owner": "sofia_live_studio:handover_test"}},
            {"at": at(119), "lock": None, "reservation": None},
            {"at": at(30), "lock": {"owner": "generate_video_from_photo"},
             "reservation": {"owner": "company_tick:2026-12-10#reel_1"}},
        ]
        (live / "logs" / "gpu_owner_transitions.jsonl").write_text(
            "\n".join(json.dumps(t) for t in transitions), encoding="utf-8")
        gg_history = gg_root / "history.json"
        gg_args = [str(TOOLS / "blocker_status.py"), "--studio", str(gg_studio),
                   "--golden-run", str(gg_run), "--live-studio", str(live),
                   "--history", str(gg_history)]
        result = run(gg_args, expect=(1,))
        out = result.stdout
        check("GOLDEN", "Golden LTX a7a03ebc: HOLD_HOST_EVENT" in out,
              "стоп движка из студии виден как HOLD_HOST_EVENT")
        check("GOLDEN", "GOLDEN a7a03ebc: стоп по событию хоста 141839" in out
              and "только владелец" in out,
              "вердикт называет событие и что снять его может только владелец")
        check("GOLDEN", "клипов 0" in out and "LTX_Segments" in out and "vram_watchdog" in out,
              "чекпойнт и причина блокировки видео-этапа показаны")
        check("GPU", "последний известный владелец: основная студия (generate_video_from_photo)" in out,
              "текущий владелец GPU взят из последней записи журнала и квитанций")
        check("GPU", "передач владельца: 2" in out and "main->live ×1" in out and "live->main ×1" in out,
              "передачи main↔live посчитаны, свободные промежутки не считаются передачей")
        check("GPU", "взяла 2, отдала 2, уступила 1, отказано 1" in out,
              "квитанции за окно посчитаны, старые и обрезанная строка пропущены")
        check("GPU", "захватов поверх чужой работы: 1" in out and "ждал резюм Golden" in out
              and "GPU: Live Studio взяла GPU 1 раз" in out,
              "захват при ожидающем Golden — отдельный блокер с примером")
        saved = json.loads(gg_history.read_text(encoding="utf-8"))["snapshots"][-1]
        check("GOLDEN", saved["golden_state"] == "HOLD_HOST_EVENT" and saved["golden_host_event"] == 141839
              and saved["gpu_handovers"] == 2,
              "состояние Golden и передачи GPU сохраняются в снимок")

        # Журнал смен молчит (так было 10.12 после 06:34): владелец берётся из снимков квитанций.
        result = run([str(TOOLS / "blocker_status.py"),
                      "--gpu-receipts", str(live / "logs" / "gpu_receipts.jsonl"),
                      "--history", str(gg_history), "--no-write"], expect=(0, 1))
        check("GPU", "последний известный владелец: свободен" in result.stdout
              and "передач владельца: 0" in result.stdout,
              "без журнала смен владелец и передачи считаются по снимкам в квитанциях")

        # Владелец снял стоп переименованием, резюм ждёт GPU: стоп-блокера больше нет.
        stop_file.rename(stop_dir / "STOPPED_BY_HOST_EVENT.cleared_by_owner_20261210.json")
        (gg_run / "result_LTX_Segments.json").unlink()
        pending = gg_root / "golden_resume_pending.json"
        pending.write_text(json.dumps({"run_id": gg_run.name}), encoding="utf-8")
        waiter = gg_root / "golden_receipts.jsonl"
        # Формат ожидателя golden_waiter.py: время с зоной, why — список блокеров.
        waiter.write_text("\n".join(json.dumps(r) for r in (
            {"at": "2026-12-09T20:11:33+02:00", "event": "waiting", "pid": 1},
            {"at": "2026-12-09T21:45:45+02:00", "event": "blocked",
             "why": ["gpu_run_reservation.json present", "VRAM 18651 MiB >= 4000"], "vram_mib": 18651},
        )) + "\n", encoding="utf-8")
        result = run([str(TOOLS / "blocker_status.py"), "--golden-run", str(gg_run),
                      "--golden-stop", str(stop_file), "--golden-pending", str(pending),
                      "--golden-receipts", str(waiter), "--history", str(gg_history)], expect=(0, 1))
        out = result.stdout
        check("GOLDEN", "WAITING_GPU" in out and "GOLDEN a7a03ebc: стоп" not in out,
              "после снятия стопа Golden ждёт GPU, блокер стопа ушёл")
        check("GOLDEN", "квитанция ожидателя: blocked" in out
              and "gpu_run_reservation.json present; VRAM 18651" in out,
              "последняя квитанция ожидателя Golden показана")
        check("GPU", "GPU-передачи: NOT_MEASURED" in out,
              "без квитанций Live Studio честно NOT_MEASURED, а не ноль")

        # Ничего из Golden/GPU нет — трекер работает как раньше.
        result = run([str(TOOLS / "blocker_status.py"), "--queue", str(live_queue),
                      "--history", str(bl_history), "--no-write"], expect=(1,))
        check("GOLDEN", "Golden LTX: NOT_MEASURED" in result.stdout,
              "без источников Golden секция помечена NOT_MEASURED")

        print(f"\n=== 17. Автопилот: прогон без человека ===")
        ap_root = work / "autopilot"
        ap_studio = ap_root / "studio"
        ap_studio.mkdir(parents=True)
        ap_media = ap_root / "media"
        ap_media.mkdir(parents=True)

        conn = sqlite3.connect(ap_studio / "content_queue.db")
        conn.execute("CREATE TABLE content_items (id INTEGER, created_at TEXT, "
                     "published_at TEXT, type TEXT, status TEXT, instagram_media_id TEXT)")
        ap_rows, ap_index = [], 0
        for kind, state, count, has_id in [("story", "published", 6, True),
                                           ("reel", "review_needed", 7, False),
                                           ("post", "approved", 3, False)]:
            for _ in range(count):
                ap_index += 1
                ap_rows.append((ap_index, "2026-08-01",
                                "2026-09-08" if has_id else None, kind, state,
                                f"1787477115356{ap_index:04d}" if has_id else None))
        conn.executemany("INSERT INTO content_items VALUES (?,?,?,?,?,?)", ap_rows)
        conn.commit()
        conn.close()
        write_png(ap_media / "sofia_reel_bad.png", 1080, 1220)

        ap_status = ap_root / "status.json"
        ap_log = ap_root / "log.json"
        result = run([str(TOOLS / "autopilot.py"), "--studio", str(ap_studio),
                      "--media-dir", str(ap_media), "--report-dir", str(ap_root / "reports"),
                      "--status", str(ap_status), "--log", str(ap_log),
                      "--blocker-history", str(ap_root / "blockers.json"),
                      "--snapshots", str(ap_root / "snapshots.json"),
                      "--memory", str(ap_root / "memory.json"),
                      "--plan-out", str(ap_root / "plan.md")], expect=(0, 1, 2))
        check("AUTOPILOT", ap_status.exists() and ap_log.exists(),
              "прогон оставляет статус и журнал — тихий сбой будет виден")
        ap = json.loads(ap_status.read_text(encoding="utf-8"))
        check("AUTOPILOT", ap["blockers_verdict"] == "BLOCKED" and ap["reels_published"] == 0,
              "операционный статус снимает вердикт блокеров и счётчики Reels")
        check("AUTOPILOT", ap["media_ratio_violations"] == 1,
              "нарушения формата попадают в статус")
        check("AUTOPILOT", all(key not in ap for key in
                               ("followers", "reach", "followers_baseline")),
              "метрик аудитории в операционном статусе нет: репозиторий может быть публичным")
        reports = list((ap_root / "reports").glob("cycle_*.md"))
        check("AUTOPILOT", len(reports) == 1 and "Growth Engine" in
              reports[0].read_text(encoding="utf-8"),
              "полный отчёт сохранён локально отдельным файлом")
        runs = json.loads(ap_log.read_text(encoding="utf-8"))["runs"]
        check("AUTOPILOT", len(runs) == 1 and "blockers_verdict" in runs[0],
              "журнал накапливает прогоны для контроля автоматики")
        check("AUTOPILOT", "--push" not in result.stdout and "Push:" not in result.stdout,
              "без --push ничего не отправляется: по умолчанию только локальные файлы")

        print(f"\n=== 18. Снимок переживает свои источники ===")
        # Снимок хранится дольше файлов, из которых собран: временный каталог
        # прогона исчезает, студию переносят, выгрузку удаляют. Пока источника
        # нет, проверить подлинность нечем — и выдавать такой снимок за REAL
        # нельзя: именно так фикстура однажды попала в отчёт как реальные метрики.
        orphan = work / "orphan_snapshots.json"
        orphan_memory = work / "orphan_memory.json"
        payload = json.loads(snapshots.read_text(encoding="utf-8"))
        gone = work / "gone" / "content_queue.db"
        for source in payload["sources"]:
            source["path"] = str(gone)
        orphan.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(orphan),
                      "--days", "0", "--summary", "--write-memory", str(orphan_memory)],
                     expect=(0, 1))
        check("UNVERIFIABLE", "EVIDENCE: UNVERIFIABLE" in result.stdout,
              "снимок с исчезнувшими источниками не остаётся REAL")
        check("UNVERIFIABLE", "файл недоступен" in result.stdout,
              "в списке источников прямо сказано, что файла нет")
        check("UNVERIFIABLE", "GROWTH LOOP: PARTIAL" in result.stdout,
              "неподтверждаемые данные не закрывают цикл как VERIFIED")
        check("UNVERIFIABLE", "ingest_insights.py --studio" in result.stdout,
              "названо, чем чинить: пересбор данных со студии")
        orphan_stored = json.loads(orphan_memory.read_text(encoding="utf-8"))
        check("UNVERIFIABLE", orphan_stored["evidence_label"] == "UNVERIFIABLE",
              "в growth memory записана неподтверждаемость, а не REAL")
        check("UNVERIFIABLE", all(entry["evidence_label"] == "UNVERIFIABLE"
                                  for entry in orphan_stored["entries"].values()),
              "каждая запись памяти несёт метку своего источника")
        result = run([str(TOOLS / "trend_radar.py"), "--json", "--memory", str(orphan_memory)],
                     expect=(0, 2))
        orphan_backlog = json.loads(result.stdout)["backlog"]
        check("UNVERIFIABLE", not any(i["evidence_label"] == "REAL" for i in orphan_backlog),
              "неподтверждаемая память не двигает бэклог как измеренная")
        # Живой снимок тем же путём остаётся REAL: проверка не должна глушить реальные данные.
        result = run([str(TOOLS / "growth_kpi.py"), "--snapshots", str(snapshots),
                      "--days", "0", "--summary"], expect=(0, 1))
        check("UNVERIFIABLE", "EVIDENCE: REAL" in result.stdout,
              "снимок с существующими источниками по-прежнему REAL")

        print(f"\n=== 19. План не повторяется неделя за неделей ===")
        # Ранжирование детерминировано, а замеров, которые его сдвинули бы, ещё нет.
        # Без прокрутки генератор выдавал один и тот же план с теми же хуками каждую
        # неделю — это бесполезно владельцу и попадает под понижение за неоригинальность.
        plans_dir = work / "plans"
        no_memory = work / "rotation_memory.json"

        def gen(start: str, name: str) -> dict:
            out = plans_dir / name
            run([str(TOOLS / "plan_builder.py"), "--days", "14", "--start", start,
                 "--memory", str(no_memory), "--out", str(out)])
            rows = {}
            for line in out.read_text(encoding="utf-8").splitlines():
                if not line.startswith("| 20"):
                    continue
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                rows.setdefault(cells[2], []).append((cells[3], cells[4]))
            return rows

        first = gen("2026-11-03", "CONTENT_PLAN_2026-11-03_14d.md")
        second = gen("2026-11-17", "CONTENT_PLAN_2026-11-17_14d.md")
        core_first = {hook for _, hook in first.get("Reel (ядро)", [])}
        core_second = {hook for _, hook in second.get("Reel (ядро)", [])}
        check("ROTATION", core_first and core_second and core_first != core_second,
              "хуки ядра во втором плане не те же, что в первом")
        exp_first = {fmt for fmt, _ in first.get("Reel (эксперимент)", [])}
        exp_second = {fmt for fmt, _ in second.get("Reel (эксперимент)", [])}
        check("ROTATION", exp_first and exp_second and exp_first != exp_second,
              "эксперименты прокручиваются: следующая гипотеза получает слот")
        all_first = [hook for rows in first.values() for _, hook in rows]
        check("ROTATION", all(hook != "ЗАПОЛНИТЬ: хука для формата нет в hook_bank.json"
                             for hook in all_first),
              "у каждого поставленного формата есть хук в банке")
        repeat = gen("2026-11-17", "CONTENT_PLAN_2026-11-17_14d.md")
        check("ROTATION", repeat == second,
              "повторный прогон той же даты даёт тот же план, а не уползает по банку")

        print(f"\n=== 20. Изоляция: репозиторий не загрязнён ===")
        real_snapshots = BASE / "data" / "followers_snapshots.json"
        check("ISOLATION", not real_snapshots.exists() or "SYNTHETIC" not in
              real_snapshots.read_text(encoding="utf-8"),
              "синтетика не попала в data/followers_snapshots.json")

        check("ISOLATION", plans_fingerprint() == plans_before,
              "каталог plans/ репозитория не изменён ни одним прогоном теста")
        check("ISOLATION", not (BASE / "data" / "blocker_status.json").exists(),
              "история блокеров из тестов не попала в data/")
        check("ISOLATION", not (BASE / "data" / "autopilot_status.json").exists()
              and not (BASE / "reports" / "autopilot").exists(),
              "артефакты автопилота из тестов не попали в репозиторий")
        stored_memory = json.loads((BASE / "data" / "growth_memory.json").read_text(encoding="utf-8"))
        check("ISOLATION", not stored_memory.get("entries") and not stored_memory.get("baseline"),
              "growth memory в репозитории не затронута прогонами тестов")

    print("\n" + "=" * 60)
    print(f"PASS: {len(PASSED)}   FAIL: {len(FAILED)}")
    if FAILED:
        for item in FAILED:
            print(f"  FAILED — {item}")
        return 1
    print("E2E цикл TREND → CONTENT → PUBLICATION → INSIGHTS → MEMORY → DECISION: VERIFIED")
    print("(на синтетических данных; на реальных данных Sofia — см. отчёт KPI)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
