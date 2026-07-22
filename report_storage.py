"""报告持久化与临时文件生命周期管理。"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


TEMP_TTL_HOURS = 24
REPORT_SCHEMA_VERSION = "2.1"


class ReportStorage:
    def __init__(self, directory: str, temp_ttl_hours: int = TEMP_TTL_HOURS):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.temp_ttl = timedelta(hours=temp_ttl_hours)

    def _safe_path(self, filename: str) -> Path:
        path = (self.directory / filename).resolve()
        if path.parent != self.directory:
            raise ValueError("非法报告路径")
        return path

    def write_json(self, filename: str, payload: dict) -> Path:
        path = self._safe_path(filename)
        with path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)
        return path

    def write_text(self, filename: str, content: str) -> Path:
        path = self._safe_path(filename)
        path.write_text(content, encoding="utf-8")
        return path

    def delete_temp(self, temp_id: str) -> bool:
        if not temp_id.startswith("temp_"):
            return False
        path = self._safe_path(f"{temp_id}.json")
        if path.exists():
            path.unlink()
            return True
        return False

    def cleanup_expired_temps(self, now: Optional[datetime] = None) -> int:
        now = now or datetime.now()
        removed = 0
        for path in self.directory.glob("temp_*.json"):
            modified = datetime.fromtimestamp(path.stat().st_mtime)
            if now - modified >= self.temp_ttl:
                path.unlink()
                removed += 1
        return removed

    def list_reports(self) -> list:
        reports = []
        for path in self.directory.glob("*.json"):
            if path.name.startswith("temp_"):
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            reports.append({
                "report_id": path.stem,
                "game_name": data.get("game_name"),
                "phase_tag": data.get("phase_tag"),
                "gen_time": data.get("gen_time"),
                "schema_version": data.get("schema_version", "legacy"),
            })
        return sorted(reports, key=lambda item: item.get("gen_time") or "", reverse=True)
