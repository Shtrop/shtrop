#!/usr/bin/env python3
"""Трекер состояния блокеров публикации: сдвинулись они или нет.

Цикл роста меряет метрики аккаунта, но рост упирается не в них, а в три
блокера. Этот скрипт считает их состояние по журналам и медиа, сохраняет
снимок и показывает изменение с прошлого раза — чтобы было видно, работает
ли починка, а не только «стало ли больше подписчиков».

Отслеживается:
  1. REELS      — сколько единиц типа reel/video есть и сколько опубликовано.
  2. ФОРМАТ     — файлы вне допустимого соотношения или ниже минимума ширины.
  3. EVIDENCE   — сколько доказательств не заполняется и сколько разжалований.
  плюс РЕЗЕРВ   — одобренное, но неопубликованное.
  плюс ПРИЧИНЫ  — почему отбракованы Reels (гардероб, мерцание, подпись…):
                  «рендер не работает» и «рендер работает, но ролики не проходят
                  ревью» требуют разных починок, и путать их нельзя.
  плюс GOLDEN   — где стоит Golden LTX-прогон: стоп по событию хоста (снимает
                  только владелец), заблокированный этап, ожидание GPU.
  плюс GPU      — кто держит GPU и сколько раз он переходил между основной
                  студией и SofiaLiveStudio, с захватами поверх чужой работы.

Живая очередь студии лежит не в дереве студии, а в каталоге OpenClaw
(путь записан в config/*.json и scripts/*.py студии). Без неё трекер видит только старые
копии из evidence и показывает состояние на дату копии. Поэтому путь к
живой очереди берётся из конфигов студии, а --queue задаёт его явно.

Только чтение. Ничего не публикует и не меняет состояние студии.

Пример:
    python blocker_status.py --studio "D:\\AI_CONTENT\\Sofia" \
        --media-dir "D:\\AI_CONTENT\\Sofia\\video_ready" \
        --golden-run "D:\\Sofia_Run\\golden_run\\a7a03ebc…" \
        --golden-pending "C:\\temp\\golden_resume_pending.json" \
        --live-studio "D:\\AI_CONTENT\\SofiaLiveStudio"
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8  # noqa: E402
import gpu_golden  # noqa: E402
from ingest_insights import discover  # noqa: E402
from publish_doctor import (  # noqa: E402
    EVIDENCE_PATTERN, MIN_IMAGE_WIDTH, MIN_VIDEO_WIDTH, SERVICE_FILE_HINTS,
    image_size, nearest_ratio, video_size,
)
from publish_funnel import REELS_HINTS, TERMINAL_BAD, columns_of, pick  # noqa: E402

TYPE_COLUMNS = ("type", "media_type", "content_type")
STATUS_COLUMNS = ("status", "state")
ERROR_COLUMNS = ("error_message", "failure_reason", "detail")
DATE_COLUMNS = ("created_at", "updated_at", "created")
MEDIA_SUFFIXES = {".jpg", ".jpeg", ".png", ".mp4", ".mov"}

# Причины отбраковки Reels по тексту ошибки студии. Порядок важен: первое
# совпадение выигрывает (у «superseded» есть и слова про ремонт, и про причину).
REEL_CAUSES = (
    ("SUPERSEDED", "заменён ремонтной версией (не отдельная потеря)",
     ("superseded by",)),
    ("STALE", "устарел до публикации (окно свежести)",
     ("stale",)),
    ("WARDROBE", "гардероб / brand safety (халат, sleepwear)",
     ("robe", "sleepwear", "boudoir", "brand safety", "lingerie")),
    ("FLICKER", "мерцание, скачки яркости, фризы",
     ("flicker", "luma", "stutter", "freeze")),
    ("REPAIR_FAILED", "ремонт не дал проходного финала",
     ("repair round", "not repairable")),
    ("STORY", "картинка не совпадает с текстом / сюжет не доходит",
     ("story/visual mismatch", "story-payoff", "narration", "never deliver",
      "caption claims", "b-roll")),
    ("CAPTION", "ни одна подпись не прошла caption guard",
     ("no_caption_passed_guard",)),
    ("EVIDENCE", "нет доказательства гейта (evidence_missing)",
     ("evidence_missing", "approval_evidence_error")),
    ("QUALITY_GATE", "финальный гейт качества / video gate",
     ("quality_gate_failed", "final_quality", "video_gate_failed")),
    ("RENDER", "рендер / формат / GPU",
     # Не просто «render»: панель пишет «re-render» в советах по ремонту.
     ("render failed", "render_failed", "render error", "ratio", "resolution",
      "vram", "cuda", "out of memory", "timeout")),
)
CAUSE_LABELS = {code: label for code, label, _ in REEL_CAUSES}
# Абсолютный путь Windows или POSIX-путь, начинающийся сразу после кавычки:
# в описаниях конфигов встречаются фразы вида «(content_queue.db» — их не брать.
QUEUE_PATH_PATTERN = re.compile(
    r"(?:[A-Za-z]:[\\/]|(?<=[\"'])/)[^\"'\n,;()]*?content_queue\.db", re.IGNORECASE)


def reel_cause(text: str) -> str:
    lowered = text.lower()
    for code, _, needles in REEL_CAUSES:
        # Слово должно начинаться с иглы: «robe» не должно ловить «ffprobe».
        if any(re.search(r"(?<![a-z])" + re.escape(needle), lowered) for needle in needles):
            return code
    return "OTHER"


def configured_queues(studio: Path | None) -> list[Path]:
    """Живая очередь, на которую указывают конфиги и скрипты студии, если она доступна."""
    if not studio:
        return []
    sources = sorted((studio / "config").glob("*.json")) + sorted((studio / "scripts").glob("*.py"))
    found: set[Path] = set()
    for path in sources:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for raw in QUEUE_PATH_PATTERN.findall(text):
            candidate = Path(raw.replace("\\\\", "\\"))
            if candidate.is_file():
                found.add(candidate)
    return sorted(found)


def scan_journals(paths: list[Path], recent_days: int = 30) -> dict:
    """Состояние очереди: типы, статусы, доказательства."""
    by_kind: dict[str, Counter] = {}
    evidence = Counter()
    demotions = 0
    caption_failures = 0
    reel_causes = Counter()
    recent_causes = Counter()
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=recent_days)).date().isoformat()

    for path in paths:
        try:
            connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        except sqlite3.Error:
            continue
        try:
            tables = [row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view')")]
            for table in tables:
                columns = columns_of(connection, table)
                status_column = pick(columns, STATUS_COLUMNS)
                type_column = pick(columns, TYPE_COLUMNS)
                error_column = pick(columns, ERROR_COLUMNS)

                if status_column and type_column:
                    try:
                        rows = connection.execute(
                            f'SELECT "{type_column}", "{status_column}" FROM "{table}"').fetchall()
                    except sqlite3.Error:
                        rows = []
                    for kind, status in rows:
                        bucket = by_kind.setdefault(str(kind or "UNKNOWN").lower(), Counter())
                        bucket[str(status or "UNKNOWN").lower()] += 1

                if status_column and type_column and error_column:
                    date_column = pick(columns, DATE_COLUMNS)
                    date_sql = f'"{date_column}"' if date_column else "NULL"
                    try:
                        rows = connection.execute(
                            f'SELECT "{type_column}", "{status_column}", "{error_column}", '
                            f'{date_sql} FROM "{table}"').fetchall()
                    except sqlite3.Error:
                        rows = []
                    for kind, status, error, created in rows:
                        kind_text = str(kind or "").lower()
                        status_text = str(status or "").lower()
                        if not any(hint in kind_text for hint in REELS_HINTS):
                            continue
                        if "publish" in status_text or not error:
                            continue
                        cause = reel_cause(str(error))
                        reel_causes[cause] += 1
                        if created and str(created)[:10] >= cutoff:
                            recent_causes[cause] += 1

                if error_column:
                    try:
                        rows = connection.execute(
                            f'SELECT "{error_column}" FROM "{table}"').fetchall()
                    except sqlite3.Error:
                        rows = []
                    for (value,) in rows:
                        if not value:
                            continue
                        text = str(value)
                        evidence.update(m.lower() for m in EVIDENCE_PATTERN.findall(text))
                        if "demoted to review" in text:
                            demotions += 1
                        if "no_caption_passed_guard" in text:
                            caption_failures += 1
        finally:
            connection.close()

    reels_total = reels_published = 0
    approved_unpublished = 0
    for kind, statuses in by_kind.items():
        published = sum(count for status, count in statuses.items() if "publish" in status)
        if any(hint in kind for hint in REELS_HINTS):
            reels_total += sum(statuses.values())
            reels_published += published
        approved_unpublished += sum(
            count for status, count in statuses.items()
            if "approve" in status and "publish" not in status)

    return {
        "reels_total": reels_total,
        "reels_published": reels_published,
        "approved_unpublished": approved_unpublished,
        "evidence_keys_missing": len(evidence),
        "evidence_missing_total": sum(evidence.values()),
        "caption_failures": caption_failures,
        "demotions": demotions,
        "reel_causes": dict(reel_causes.most_common()),
        "reel_causes_recent": dict(recent_causes.most_common()),
        "recent_days": recent_days,
        "by_kind": {kind: dict(statuses) for kind, statuses in sorted(by_kind.items())},
    }


def scan_media(media_dir: Path | None) -> dict:
    """Сколько публикуемых файлов не проходит по формату и разрешению."""
    if not media_dir or not media_dir.exists():
        return {"checked": None, "ratio_violations": None, "resolution_violations": None}

    checked = ratio_bad = resolution_bad = 0
    for path in media_dir.rglob("*"):
        if path.suffix.lower() not in MEDIA_SUFFIXES:
            continue
        if any(hint in path.name.lower() for hint in SERVICE_FILE_HINTS):
            continue
        is_video = path.suffix.lower() in (".mp4", ".mov")
        size = video_size(path) if is_video else image_size(path)
        if not size:
            continue
        checked += 1
        width, height = size
        if nearest_ratio(width, height)[2] > 0.01:
            ratio_bad += 1
        if width < (MIN_VIDEO_WIDTH if is_video else MIN_IMAGE_WIDTH):
            resolution_bad += 1
    return {"checked": checked, "ratio_violations": ratio_bad,
            "resolution_violations": resolution_bad}


def delta(current, previous) -> str:
    """Изменение с прошлого снимка, со знаком и направлением."""
    if current is None or previous is None:
        return ""
    change = current - previous
    if change == 0:
        return "  (без изменений)"
    return f"  ({change:+d})"


def verdict(current: dict) -> tuple[str, list[str]]:
    """Общий вердикт и что именно ещё держит рост."""
    open_blockers = []
    def real(counts: dict | None) -> dict:
        return {code: count for code, count in (counts or {}).items() if code != "SUPERSEDED"}

    causes = real(current.get("reel_causes"))
    recent = real(current.get("reel_causes_recent"))
    # Главную причину называем по свежим роликам: старые отказы уже могли быть починены.
    ranked, window = (recent, f" за {current.get('recent_days')} дн.") if recent else (causes, "")
    top = max(ranked.items(), key=lambda item: item[1]) if ranked else None
    top_text = (f"; главная причина отбраковки{window} — "
                f"{CAUSE_LABELS.get(top[0], top[0])} ×{top[1]}" if top else "")
    if current["reels_total"] and not current["reels_published"]:
        open_blockers.append(
            f"REELS: {current['reels_total']} в очереди, опубликовано 0 — "
            f"нефолловерского охвата нет{top_text}")
    elif current["reels_published"] and causes:
        lost = sum(causes.values())
        if lost > current["reels_published"]:
            open_blockers.append(
                f"REELS-РЕВЬЮ: рендер работает ({current['reels_published']} опубликовано), "
                f"но {lost} отбраковано или застряло{top_text}")
    if current.get("resolution_violations"):
        open_blockers.append(
            f"ФОРМАТ: {current['resolution_violations']} файлов ниже минимальной ширины")
    elif current.get("ratio_violations"):
        open_blockers.append(
            f"ФОРМАТ: {current['ratio_violations']} файлов вне допустимого соотношения")
    for item in (gpu_golden.golden_blocker(current.get("golden") or {}),
                 gpu_golden.gpu_blocker(current.get("gpu") or {})):
        if item:
            open_blockers.append(item)
    if current["evidence_keys_missing"] >= 5:
        open_blockers.append(
            f"EVIDENCE: {current['evidence_keys_missing']} ключей не заполняется, "
            f"{current['demotions']} разжалований одобренного")
    return ("BLOCKED" if open_blockers else "CLEAR"), open_blockers


def main() -> int:
    force_utf8()
    base = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--studio", type=Path, help="корень студии")
    parser.add_argument("--media-dir", type=Path, help="каталог с готовым медиа")
    parser.add_argument("--queue", type=Path, action="append", default=[],
                        help="живая очередь публикатора (content_queue.db), если она вне студии; "
                             "по умолчанию берётся из config/*.json и scripts/*.py студии")
    parser.add_argument("--recent-days", type=int, default=30,
                        help="окно свежих отказов Reels, по которому называется главная причина")
    golden = parser.add_argument_group("Golden и GPU (файлы на ПК студии; нет файла — NOT_MEASURED)")
    golden.add_argument("--golden-run", type=Path, help="каталог чекпойнта Golden (checkpoint.json, result_*.json)")
    golden.add_argument("--golden-stop", type=Path,
                        help="файл стопа движка; по умолчанию <студия>/" + str(gpu_golden.HOST_STOP_RELATIVE))
    golden.add_argument("--golden-pending", type=Path, help="сигнал ожидающего резюма (golden_resume_pending.json)")
    golden.add_argument("--golden-receipts", type=Path, action="append", default=[],
                        help="квитанции ожидателя Golden (golden_receipts.jsonl)")
    golden.add_argument("--live-studio", type=Path,
                        help="корень SofiaLiveStudio: читаются logs/gpu_receipts.jsonl и gpu_owner_transitions.jsonl")
    golden.add_argument("--gpu-receipts", type=Path, action="append", default=[],
                        help="квитанции LiveLease, если не из --live-studio")
    golden.add_argument("--gpu-transitions", type=Path, action="append", default=[],
                        help="журнал смен владельца GPU, если не из --live-studio")
    golden.add_argument("--gpu-hours", type=int, default=24, help="окно для передач GPU, часов")
    parser.add_argument("--history", type=Path, default=base / "data" / "blocker_status.json")
    parser.add_argument("--no-write", action="store_true", help="не сохранять снимок")
    args = parser.parse_args()

    gpu_sources = (args.golden_run, args.golden_stop, args.golden_pending, args.golden_receipts,
                   args.live_studio, args.gpu_receipts, args.gpu_transitions)
    if not args.studio and not args.media_dir and not args.queue and not any(gpu_sources):
        parser.error("нужен --studio, --queue, --media-dir и/или источники Golden/GPU")

    journals = []
    missing = [path for path in args.queue if not path.is_file()]
    for path in missing:
        print(f"WARN: очередь не найдена: {path}", file=sys.stderr)
    live = [path for path in args.queue if path.is_file()] or configured_queues(args.studio)
    if live:
        # Живая очередь — источник правды; копии из evidence дали бы устаревшие
        # цифры и задвоение, поэтому при живой очереди они не читаются.
        journals = live
    elif args.studio:
        journals = [p for p in discover(args.studio)
                    if p.suffix.lower() in (".db", ".sqlite", ".sqlite3")]
    if not journals and not args.media_dir and not any(gpu_sources):
        print("BLOCKED: журналов публикатора не найдено.")
        return 2

    current = scan_journals(journals, args.recent_days) if journals else {
        "reels_total": 0, "reels_published": 0, "approved_unpublished": 0,
        "evidence_keys_missing": 0, "evidence_missing_total": 0,
        "caption_failures": 0, "demotions": 0, "by_kind": {}}
    current.update(scan_media(args.media_dir))
    golden_state = gpu_golden.scan_golden(args.golden_run, args.studio, args.golden_stop,
                                          args.golden_pending, args.golden_receipts)
    live_receipts, live_transitions = gpu_golden.default_live_logs(args.live_studio)
    gpu_state = gpu_golden.scan_gpu(args.gpu_receipts + live_receipts,
                                    args.gpu_transitions + live_transitions, args.gpu_hours)
    current.update(gpu_golden.snapshot_fields(golden_state, gpu_state))
    current["measured_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    history = {"schema_version": "1.0", "snapshots": []}
    if args.history.exists():
        try:
            history = json.loads(args.history.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"WARN: {args.history} повреждён, история начата заново", file=sys.stderr)
    previous = history.get("snapshots", [])[-1] if history.get("snapshots") else None

    print("=== Состояние блокеров публикации ===\n")
    if journals:
        source = "живая очередь" if live else "найдено в студии (может быть старой копией)"
        print(f"Источник ({source}):")
        for path in journals:
            print(f"  {path}")
        print()
    if previous:
        print(f"Сравнение с {previous['measured_at'][:16]}\n")
    else:
        print("Первый снимок: сравнивать пока не с чем.\n")

    rows = [
        ("Reels в очереди", "reels_total"),
        ("Reels опубликовано", "reels_published"),
        ("Одобрено, не опубликовано", "approved_unpublished"),
        ("Файлов проверено", "checked"),
        ("Вне соотношения", "ratio_violations"),
        ("Ниже минимума ширины", "resolution_violations"),
        ("Ключей evidence пустует", "evidence_keys_missing"),
        ("Отбраковок подписи", "caption_failures"),
        ("Разжалований одобренного", "demotions"),
    ]
    for label, key in rows:
        value = current.get(key)
        shown = "NOT_MEASURED" if value is None else str(value)
        change = delta(value, (previous or {}).get(key))
        print(f"  {label:<28} {shown:<14}{change}")

    if current.get("by_kind"):
        print("\n  По типу контента (всего / опубликовано):")
        for kind, statuses in current["by_kind"].items():
            total = sum(statuses.values())
            published = sum(count for status, count in statuses.items() if "publish" in status)
            blocked = sum(count for status, count in statuses.items()
                          if any(bad in status for bad in TERMINAL_BAD))
            print(f"    {kind:<14} {total:<5} / {published:<5}"
                  + (f"  отбраковано: {blocked}" if blocked else ""))

    if current.get("reel_causes"):
        recent = current.get("reel_causes_recent") or {}
        print("\n  Почему Reels не опубликованы (по тексту ошибки студии):")
        print(f"    {'причина':<14} {'всего':<6} {'за ' + str(current.get('recent_days')) + ' дн.':<9}")
        for code, count in current["reel_causes"].items():
            print(f"    {code:<14} {count:<6} {recent.get(code, 0):<9} "
                  f"{CAUSE_LABELS.get(code, 'прочее')}")

    for line in gpu_golden.render(golden_state, gpu_state, previous, delta):
        print(line)

    state, open_blockers = verdict(current)
    print(f"\n  ВЕРДИКТ: {state}")
    for item in open_blockers:
        print(f"    • {item}")
    if state == "CLEAR":
        print("    Блокеры, которые видны по данным, закрыты.")

    if not args.no_write:
        history.setdefault("snapshots", []).append(current)
        history["snapshots"] = history["snapshots"][-24:]  # история не растёт бесконечно
        args.history.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.history.with_suffix(args.history.suffix + ".tmp")
        tmp.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(args.history)
        print(f"\n  Снимок сохранён: {args.history}")

    return 0 if state == "CLEAR" else 1


if __name__ == "__main__":
    raise SystemExit(main())
