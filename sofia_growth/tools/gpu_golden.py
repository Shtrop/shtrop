"""Состояние Golden LTX и передач GPU между основной студией и SofiaLiveStudio.

Трекер блокеров видит очередь публикатора, но Reels упираются ещё и в GPU:
Golden-прогон (чекпойнт a7a03ebc) стоит на стопе по событию хоста, а GPU
делят две студии. Этот модуль читает их файлы и сводит в цифры для снимка.

Источники (все необязательные; нет файла — NOT_MEASURED, а не ошибка):
  * каталог чекпойнта Golden: checkpoint.json, result_<этап>.json, run_claim.json;
  * стоп движка: <студия>/improvement_engine/sandbox/ltx25_engine/STOPPED_BY_HOST_EVENT.json
    (снимает только владелец, переименованием файла);
  * сигнал ожидающего резюма: C:\\temp\\golden_resume_pending.json;
  * квитанции ожидателя Golden: golden_receipts.jsonl (JSON на строку);
  * SofiaLiveStudio: logs/gpu_receipts.jsonl (acquired/denied/released/yield со
    снимком арбитра) и logs/gpu_owner_transitions.jsonl (смены владельца
    gpu_render.lock и gpu_run_reservation.json).

Время в этих файлах локальное (без зоны), поэтому окно считается от локального
«сейчас» той машины, где запущен трекер. Только чтение.
"""

from __future__ import annotations

import datetime as dt
import json
from collections import Counter
from pathlib import Path

HOST_STOP_RELATIVE = Path("improvement_engine") / "sandbox" / "ltx25_engine" / "STOPPED_BY_HOST_EVENT.json"
GOLDEN_STAGES = ("Photo", "Voice", "LTX_Segments")
OK_STATUSES = {"pass", "ok", "done", "success", "completed"}
LIVE_PREFIX = "sofia_live_studio"

GOLDEN_STATE_LABELS = {
    "HOLD_HOST_EVENT": "стоп по событию хоста, снять может только владелец",
    "BLOCKED": "этап видео заблокирован",
    "WAITING_GPU": "резюм ждёт свободный GPU",
    "CHECKPOINT": "фото и голос готовы, видео ещё не снято",
    "DONE": "видео-этап прошёл",
}


def _read_json(path: Path | None):
    if not path or not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {"_unreadable": True}


def _read_jsonl(path: Path | None) -> list[dict]:
    if not path or not path.is_file():
        return []
    rows = []
    try:
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue  # обрезанная последняя строка при записи — не повод падать
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _parse_time(value) -> dt.datetime | None:
    """Время из квитанции как локальное naive: зона, если есть, переводится в локальную."""
    if not value or not isinstance(value, str):
        return None
    try:
        moment = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is not None:
        moment = moment.astimezone().replace(tzinfo=None)
    return moment


def _row_time(row: dict) -> dt.datetime | None:
    for key in ("at", "ts", "time", "timestamp"):
        moment = _parse_time(row.get(key))
        if moment:
            return moment
    snapshot = row.get("snapshot")
    if isinstance(snapshot, dict):
        return _parse_time(snapshot.get("at"))
    return None


def _text(value) -> str:
    """Причина бывает строкой или списком (ожидатель Golden пишет список блокеров)."""
    if isinstance(value, (list, tuple)):
        return "; ".join(str(item) for item in value)
    return str(value)


def _short(text, limit: int = 140) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


# --------------------------------------------------------------------------- Golden

def scan_golden(run_dir: Path | None, studio: Path | None = None,
                host_stop: Path | None = None, pending: Path | None = None,
                receipts: list[Path] | None = None) -> dict:
    """Состояние Golden-прогона. Пустой dict — ни одного источника нет."""
    stop_path = host_stop or (studio / HOST_STOP_RELATIVE if studio else None)
    stop = _read_json(stop_path)
    checkpoint = _read_json(run_dir / "checkpoint.json") if run_dir else None
    claim = _read_json(run_dir / "run_claim.json") if run_dir else None
    pending_data = _read_json(pending)
    receipt_rows = [row for path in (receipts or []) for row in _read_jsonl(path)]

    stages = {}
    for stage in GOLDEN_STAGES:
        path = run_dir / f"result_{stage}.json" if run_dir else None
        result = _read_json(path)
        if result is None:
            continue
        status = str(result.get("status") or "UNKNOWN").upper() if not result.get("_unreadable") else "UNREADABLE"
        stages[stage] = {
            "status": status,
            "reason": _short(result.get("reason")) if result.get("reason") else None,
            "outputs": len(result.get("outputs") or []),
            "file_date": dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="minutes"),
        }

    if not any((stop, checkpoint, claim, pending_data, receipt_rows, stages)):
        return {}

    run_id = (claim or {}).get("run_id") or (run_dir.name if run_dir else None)
    golden = {
        "run_id": run_id[:8] if run_id else None,
        "anchors": len((checkpoint or {}).get("anchors") or {}) if checkpoint else None,
        "narrations": len((checkpoint or {}).get("narration") or {}) if checkpoint else None,
        "clips": len((checkpoint or {}).get("clips") or {}) if checkpoint else None,
        "stages": stages,
        "host_event": None,
        "host_stop_at": None,
        "pending": pending_data is not None,
        "last_receipt": None,
    }
    if stop is not None:
        golden["host_event"] = stop.get("event_record") if isinstance(stop, dict) else None
        golden["host_stop_at"] = stop.get("at") if isinstance(stop, dict) else None
    if receipt_rows:
        last = max(receipt_rows, key=lambda row: _row_time(row) or dt.datetime.min)
        event = last.get("event") or last.get("status") or last.get("state") or last.get("result")
        moment = _row_time(last)
        golden["last_receipt"] = {
            "event": _short(event, 60) if event else "?",
            "at": moment.isoformat(timespec="minutes") if moment else None,
            "why": _short(_text(last.get("why") or last.get("reason") or last.get("detail") or ""), 120) or None,
        }
        golden["receipts"] = len(receipt_rows)

    video = stages.get("LTX_Segments")
    if stop is not None:
        state = "HOLD_HOST_EVENT"
    elif video and video["status"].lower() in OK_STATUSES and video["outputs"]:
        state = "DONE"
    elif golden["pending"]:
        state = "WAITING_GPU"
    elif video and video["status"].lower() not in OK_STATUSES:
        state = "BLOCKED"
    else:
        state = "CHECKPOINT"
    golden["state"] = state
    return golden


# --------------------------------------------------------------------------- GPU

def party(owner) -> str:
    """Кто держит GPU: live (SofiaLiveStudio), main (основная студия) или free."""
    if not owner:
        return "free"
    return "live" if str(owner).lower().startswith(LIVE_PREFIX) else "main"


def _owner_of(row: dict) -> str | None:
    for key in ("lock", "reservation"):
        value = row.get(key)
        if isinstance(value, dict) and value.get("owner"):
            return str(value["owner"])
    return None


def _conflict(row: dict) -> str | None:
    """Почему захват GPU Live Studio пришёлся на чужую работу, или None."""
    snap = row.get("snapshot") if isinstance(row.get("snapshot"), dict) else {}
    if snap.get("golden_pending"):
        return "ждал резюм Golden"
    if snap.get("golden_pids"):
        return f"шёл Golden {snap['golden_pids']}"
    if snap.get("live_reel_runs"):
        return "шёл прогон Reel основной студии"
    reservation = snap.get("reservation")
    if isinstance(reservation, dict) and reservation.get("owner") and party(reservation["owner"]) == "main":
        return f"резервация {reservation['owner']}"
    return None


def scan_gpu(receipts: list[Path], transitions: list[Path], hours: int = 24,
             now: dt.datetime | None = None) -> dict:
    """Передачи GPU и квитанции Live Studio за последние `hours` часов."""
    receipt_rows = [row for path in receipts for row in _read_jsonl(path)]
    transition_rows = [row for path in transitions for row in _read_jsonl(path)]
    if not receipt_rows and not transition_rows:
        return {}
    # Каждая квитанция несёт снимок арбитра (render_lock, reservation) — это
    # тоже точка на линии владельца. Журнал смен может отставать или молчать,
    # а квитанции пишутся при каждой попытке Live Studio взять GPU.
    owner_points = list(transition_rows)
    for row in receipt_rows:
        snap = row.get("snapshot")
        if isinstance(snap, dict) and snap.get("at"):
            owner_points.append({"at": snap["at"], "lock": snap.get("render_lock"),
                                 "reservation": snap.get("reservation")})
    now = now or dt.datetime.now()
    since = now - dt.timedelta(hours=hours)

    def recent(rows):
        timed = [(moment, row) for row in rows if (moment := _row_time(row))]
        return sorted([(m, r) for m, r in timed if m >= since], key=lambda item: item[0])

    gpu: dict = {"gpu_window_hours": hours}

    if owner_points:
        timed = sorted(((m, r) for r in owner_points if (m := _row_time(r))), key=lambda i: i[0])
        handovers = Counter()
        last_busy = None
        for moment, row in timed:
            if moment < since:
                if party(_owner_of(row)) != "free":
                    last_busy = party(_owner_of(row))
                continue
            current = party(_owner_of(row))
            if current == "free":
                continue
            if last_busy and current != last_busy:
                handovers[f"{last_busy}->{current}"] += 1
            last_busy = current
        gpu["gpu_handovers"] = sum(handovers.values())
        gpu["gpu_handovers_by_direction"] = dict(handovers)
        if timed:
            moment, row = timed[-1]
            owner = _owner_of(row)
            gpu["gpu_owner_now"] = owner or "free"
            gpu["gpu_owner_party"] = party(owner)
            gpu["gpu_owner_since"] = moment.isoformat(timespec="minutes")

    if receipt_rows:
        window = recent(receipt_rows)
        events = Counter(str(row.get("event") or "?") for _, row in window)
        gpu["live_acquired"] = events.get("acquired", 0)
        gpu["live_denied"] = events.get("denied", 0)
        gpu["live_yielded"] = events.get("yield", 0)
        gpu["live_released"] = events.get("released", 0)
        reasons = Counter(_short(_text(row.get("why") or "?"), 90)
                          for _, row in window if row.get("event") == "denied")
        gpu["live_denied_reasons"] = dict(reasons.most_common(3))
        conflicts = []
        for moment, row in window:
            if row.get("event") != "acquired":
                continue
            why = _conflict(row)
            if why:
                conflicts.append(f"{moment.isoformat(timespec='minutes')} {row.get('owner', '?')}: {why}")
        gpu["gpu_conflicts"] = len(conflicts)
        gpu["gpu_conflict_examples"] = conflicts[-3:]
        # Захват без освобождения — GPU всё ещё у Live Studio (или процесс упал, не отдав).
        open_leases = Counter()
        for _, row in sorted(((m, r) for r in receipt_rows if (m := _row_time(r))), key=lambda i: i[0]):
            owner = row.get("owner")
            if row.get("event") == "acquired":
                open_leases[owner] += 1
            elif row.get("event") == "released" and open_leases[owner]:
                open_leases[owner] -= 1
        gpu["live_holding"] = sorted(owner for owner, count in open_leases.items() if count and owner)
    return gpu


def default_live_logs(live_studio: Path | None) -> tuple[list[Path], list[Path]]:
    if not live_studio:
        return [], []
    logs = live_studio / "logs"
    return [logs / "gpu_receipts.jsonl"], [logs / "gpu_owner_transitions.jsonl"]


# --------------------------------------------------------------------------- вывод

def golden_blocker(golden: dict) -> str | None:
    state = golden.get("state")
    run = golden.get("run_id") or "?"
    if state == "HOLD_HOST_EVENT":
        return (f"GOLDEN {run}: стоп по событию хоста {golden.get('host_event')} "
                f"(с {str(golden.get('host_stop_at') or '?')[:16]}) — снять может только владелец: "
                f"разобрать событие и переименовать STOPPED_BY_HOST_EVENT.json")
    if state == "BLOCKED":
        video = golden["stages"].get("LTX_Segments", {})
        return (f"GOLDEN {run}: этап видео {video.get('status')}"
                + (f" — {video['reason']}" if video.get("reason") else "")
                + (f" (файл от {video['file_date']})" if video.get("file_date") else ""))
    return None


def gpu_blocker(gpu: dict) -> str | None:
    if gpu.get("gpu_conflicts"):
        return (f"GPU: Live Studio взяла GPU {gpu['gpu_conflicts']} раз поверх работы основной "
                f"студии за {gpu['gpu_window_hours']} ч — последний: {gpu['gpu_conflict_examples'][-1]}")
    return None


def render(golden: dict, gpu: dict, previous: dict | None, delta) -> list[str]:
    lines: list[str] = []
    prev = previous or {}
    if golden:
        lines.append(f"\n  Golden LTX {golden.get('run_id') or ''}: {golden['state']} — "
                     f"{GOLDEN_STATE_LABELS.get(golden['state'], '')}")
        if golden.get("anchors") is not None:
            lines.append(f"    чекпойнт: кадров {golden['anchors']}, озвучек {golden['narrations']}, "
                         f"клипов {golden['clips']}{delta(golden['clips'], prev.get('golden_clips'))}")
        for stage, info in golden.get("stages", {}).items():
            lines.append(f"    {stage:<13} {info['status']:<9} файл от {info['file_date']}"
                         + (f" — {info['reason']}" if info.get("reason") else ""))
        if golden.get("host_event") is not None:
            lines.append(f"    стоп хоста: событие {golden['host_event']} с {str(golden.get('host_stop_at'))[:16]}")
        if golden.get("pending"):
            lines.append("    сигнал резюма: golden_resume_pending.json есть — Live Studio уступает GPU")
        if golden.get("last_receipt"):
            last = golden["last_receipt"]
            lines.append(f"    квитанция ожидателя: {last['event']} {last.get('at') or ''}"
                         + (f" — {last['why']}" if last.get("why") else ""))
    else:
        lines.append("\n  Golden LTX: NOT_MEASURED (нет --golden-run и файлов стопа/резюма)")

    if gpu:
        lines.append(f"\n  GPU: основная студия ↔ SofiaLiveStudio за {gpu['gpu_window_hours']} ч:")
        if "gpu_owner_now" in gpu:
            who = {"live": "Live Studio", "main": "основная студия", "free": "свободен"}[gpu["gpu_owner_party"]]
            lines.append(f"    последний известный владелец: {who} ({gpu['gpu_owner_now']}), "
                         f"запись от {gpu['gpu_owner_since']}")
            directions = ", ".join(f"{k} ×{v}" for k, v in gpu["gpu_handovers_by_direction"].items())
            lines.append(f"    передач владельца: {gpu['gpu_handovers']}"
                         f"{delta(gpu['gpu_handovers'], prev.get('gpu_handovers'))}"
                         + (f" ({directions})" if directions else ""))
        if "live_acquired" in gpu:
            lines.append(f"    Live Studio: взяла {gpu['live_acquired']}, отдала {gpu['live_released']}, "
                         f"уступила {gpu['live_yielded']}, отказано {gpu['live_denied']}")
            for reason, count in gpu.get("live_denied_reasons", {}).items():
                lines.append(f"      отказ ×{count}: {reason}")
            if gpu.get("live_holding"):
                lines.append(f"    держит сейчас (взяла, не отдала): {', '.join(gpu['live_holding'])}")
            lines.append(f"    захватов поверх чужой работы: {gpu['gpu_conflicts']}"
                         f"{delta(gpu['gpu_conflicts'], prev.get('gpu_conflicts'))}")
            for example in gpu.get("gpu_conflict_examples", []):
                lines.append(f"      {example}")
    else:
        lines.append("\n  GPU-передачи: NOT_MEASURED (нет --live-studio / --gpu-receipts)")
    return lines


def snapshot_fields(golden: dict, gpu: dict) -> dict:
    """Плоские поля для истории снимков (дельты между прогонами)."""
    fields = {
        "golden_state": golden.get("state") if golden else None,
        "golden_host_event": golden.get("host_event") if golden else None,
        "golden_clips": golden.get("clips") if golden else None,
    }
    for key in ("gpu_handovers", "gpu_conflicts", "live_acquired", "live_denied", "gpu_owner_party"):
        fields[key] = gpu.get(key) if gpu else None
    fields["golden"] = golden or None
    fields["gpu"] = gpu or None
    return fields
