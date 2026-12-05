"""SQLite WAL persistence layer for Web Agency Studio CRM."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any

from app.models import (
    BuildMode,
    CityKey,
    ContactRole,
    Lead,
    LeadStatus,
    LeadUpdate,
    UpsertLeadInput,
    VerticalKey,
)
from app.phone_ve import (
    build_whatsapp_link,
    classify_vertical,
    get_city_label,
    normalize_name_key,
    normalize_ve_phone,
    slugify_text,
)


def _utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


class LeadStore:
    """Thread-safe SQLite store for leads, generated demos, and pipeline state."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = Lock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.init_db()

    def init_db(self) -> None:
        """Create schema and indexes if absent."""
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    name_norm TEXT NOT NULL,
                    slug TEXT NOT NULL,
                    city TEXT NOT NULL,
                    city_label TEXT NOT NULL,
                    vertical TEXT NOT NULL,
                    sub_category TEXT NOT NULL DEFAULT '',
                    address TEXT NOT NULL DEFAULT '',
                    phone_raw TEXT NOT NULL DEFAULT '',
                    whatsapp_e164 TEXT,
                    is_mobile_whatsapp INTEGER NOT NULL DEFAULT 0,
                    whatsapp_url TEXT,
                    existing_website TEXT,
                    source TEXT NOT NULL DEFAULT 'manual',
                    status TEXT NOT NULL DEFAULT 'nuevo',
                    demo_slug TEXT,
                    demo_local_url TEXT,
                    vercel_url TEXT,
                    screenshot_desktop TEXT,
                    screenshot_mobile TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    last_pitch_es TEXT NOT NULL DEFAULT '',
                    detected_role TEXT NOT NULL DEFAULT 'DESCONOCIDO',
                    design_version INTEGER NOT NULL DEFAULT 0,
                    design_style TEXT NOT NULL DEFAULT '',
                    build_mode TEXT NOT NULL DEFAULT 'none',
                    design_brief TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(name_norm, city)
                );
                """
            )
            existing_cols = {
                str(r["name"])
                for r in self._conn.execute("PRAGMA table_info(leads)").fetchall()
            }
            migrations = [
                ("design_version", "INTEGER NOT NULL DEFAULT 0"),
                ("design_style", "TEXT NOT NULL DEFAULT ''"),
                ("build_mode", "TEXT NOT NULL DEFAULT 'none'"),
                ("design_brief", "TEXT NOT NULL DEFAULT ''"),
            ]
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    self._conn.execute(
                        f"ALTER TABLE leads ADD COLUMN {col_name} {col_def}"
                    )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_leads_city_vertical ON leads(city, vertical);"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);"
            )
            self._conn.commit()

    def close(self) -> None:
        """Close the SQLite connection."""
        with self._lock:
            self._conn.close()

    def _row_to_lead(self, row: sqlite3.Row) -> Lead:
        return Lead(
            id=int(row["id"]),
            name=str(row["name"]),
            slug=str(row["slug"]),
            city=row["city"],
            city_label=str(row["city_label"]),
            vertical=row["vertical"],
            sub_category=str(row["sub_category"]),
            address=str(row["address"]),
            phone_raw=str(row["phone_raw"]),
            whatsapp_e164=row["whatsapp_e164"],
            is_mobile_whatsapp=bool(row["is_mobile_whatsapp"]),
            whatsapp_url=row["whatsapp_url"],
            existing_website=row["existing_website"],
            source=str(row["source"]),
            status=row["status"],
            demo_slug=row["demo_slug"],
            demo_local_url=row["demo_local_url"],
            vercel_url=row["vercel_url"],
            screenshot_desktop=row["screenshot_desktop"],
            screenshot_mobile=row["screenshot_mobile"],
            notes=str(row["notes"]),
            last_pitch_es=str(row["last_pitch_es"]),
            detected_role=row["detected_role"],
            design_version=int(row["design_version"] or 0),
            design_style=str(row["design_style"] or ""),
            build_mode=row["build_mode"] or "none",
            design_brief=str(row["design_brief"] or ""),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def _next_unique_slug(self, base_slug: str) -> str:
        candidate = base_slug
        counter = 2
        while True:
            cur = self._conn.execute("SELECT 1 FROM leads WHERE slug = ?", (candidate,))
            if cur.fetchone() is None:
                return candidate
            candidate = f"{base_slug}-{counter}"
            counter += 1

    def upsert_lead(self, payload: UpsertLeadInput) -> tuple[Lead, bool]:
        """Insert or enrich a lead deduplicated by normalized business name + city."""
        clean_name = payload.name.strip()
        name_norm = normalize_name_key(clean_name) or slugify_text(clean_name)
        e164, is_mobile = normalize_ve_phone(payload.phone_raw)
        wa_url = build_whatsapp_link(e164) if is_mobile else None
        inferred_vertical, inferred_sub = classify_vertical(
            clean_name, payload.sub_category, ""
        )
        vertical: VerticalKey = payload.vertical or inferred_vertical
        sub_cat = payload.sub_category.strip() or inferred_sub
        city_label = get_city_label(payload.city)
        now = _utc_now_iso()

        with self._lock:
            existing = self._conn.execute(
                "SELECT * FROM leads WHERE name_norm = ? AND city = ?",
                (name_norm, payload.city),
            ).fetchone()

            if existing is None:
                base_slug = f"{slugify_text(clean_name, 34)}-{payload.city.split('_')[0]}"
                slug = self._next_unique_slug(base_slug)
                cur = self._conn.execute(
                    """
                    INSERT INTO leads (
                        name, name_norm, slug, city, city_label, vertical, sub_category,
                        address, phone_raw, whatsapp_e164, is_mobile_whatsapp, whatsapp_url,
                        existing_website, source, status, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'nuevo', ?, ?, ?)
                    """,
                    (
                        clean_name,
                        name_norm,
                        slug,
                        payload.city,
                        city_label,
                        vertical,
                        sub_cat,
                        payload.address.strip(),
                        payload.phone_raw.strip(),
                        e164,
                        1 if is_mobile else 0,
                        wa_url,
                        payload.existing_website.strip() if payload.existing_website else None,
                        payload.source,
                        payload.notes.strip(),
                        now,
                        now,
                    ),
                )
                self._conn.commit()
                row_id = cur.lastrowid
                row = self._conn.execute("SELECT * FROM leads WHERE id = ?", (row_id,)).fetchone()
                assert row is not None
                return self._row_to_lead(row), True

            # Enrich missing fields without clobbering existing CRM pipeline progress
            existing_lead = self._row_to_lead(existing)
            new_phone_raw = existing_lead.phone_raw or payload.phone_raw.strip()
            new_e164 = existing_lead.whatsapp_e164
            new_is_mobile = existing_lead.is_mobile_whatsapp
            new_wa_url = existing_lead.whatsapp_url

            if (not new_is_mobile and is_mobile) or (new_e164 is None and e164 is not None):
                new_phone_raw = payload.phone_raw.strip()
                new_e164 = e164
                new_is_mobile = is_mobile
                new_wa_url = wa_url

            new_address = existing_lead.address or payload.address.strip()
            new_sub = existing_lead.sub_category or sub_cat
            new_website = existing_lead.existing_website or (
                payload.existing_website.strip() if payload.existing_website else None
            )

            self._conn.execute(
                """
                UPDATE leads
                SET address = ?, phone_raw = ?, whatsapp_e164 = ?, is_mobile_whatsapp = ?,
                    whatsapp_url = ?, sub_category = ?, existing_website = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_address,
                    new_phone_raw,
                    new_e164,
                    1 if new_is_mobile else 0,
                    new_wa_url,
                    new_sub,
                    new_website,
                    now,
                    existing_lead.id,
                ),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM leads WHERE id = ?", (existing_lead.id,)
            ).fetchone()
            assert row is not None
            return self._row_to_lead(row), False

    def get_lead(self, lead_id: int) -> Lead | None:
        """Fetch a single lead by numeric ID."""
        with self._lock:
            row = self._conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
            return self._row_to_lead(row) if row is not None else None

    def list_leads(
        self,
        city: CityKey | None = None,
        vertical: VerticalKey | None = None,
        status: LeadStatus | None = None,
        only_whatsapp: bool = False,
        only_no_website: bool = False,
        query: str = "",
    ) -> list[Lead]:
        """List leads ordered with mobile WhatsApp prospects and most recent activity first."""
        clauses: list[str] = []
        params: list[Any] = []

        if city is not None:
            clauses.append("city = ?")
            params.append(city)
        if vertical is not None:
            clauses.append("vertical = ?")
            params.append(vertical)
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if only_whatsapp:
            clauses.append("is_mobile_whatsapp = 1")
        if only_no_website:
            clauses.append("(existing_website IS NULL OR existing_website = '')")
        if query.strip():
            like = f"%{query.strip()}%"
            clauses.append(
                "(name LIKE ? OR address LIKE ? OR sub_category LIKE ? OR phone_raw LIKE ?)"
            )
            params.extend([like, like, like, like])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT * FROM leads
            {where}
            ORDER BY is_mobile_whatsapp DESC,
                     CASE WHEN vercel_url IS NOT NULL AND vercel_url != '' THEN 0 ELSE 1 END,
                     updated_at DESC,
                     id DESC
        """
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
            return [self._row_to_lead(r) for r in rows]

    def update_lead(self, lead_id: int, patch: LeadUpdate) -> Lead | None:
        """Update editable lead fields and automatically re-normalize Venezuelan phone."""
        current = self.get_lead(lead_id)
        if current is None:
            return None

        updates: dict[str, Any] = {"updated_at": _utc_now_iso()}

        if patch.name is not None:
            clean_name = patch.name.strip()
            updates["name"] = clean_name
            updates["name_norm"] = normalize_name_key(clean_name) or current.slug
        if patch.city is not None:
            updates["city"] = patch.city
            updates["city_label"] = get_city_label(patch.city)
        if patch.vertical is not None:
            updates["vertical"] = patch.vertical
        if patch.sub_category is not None:
            updates["sub_category"] = patch.sub_category.strip()
        if patch.address is not None:
            updates["address"] = patch.address.strip()
        if patch.phone_raw is not None:
            e164, is_mobile = normalize_ve_phone(patch.phone_raw)
            updates["phone_raw"] = patch.phone_raw.strip()
            updates["whatsapp_e164"] = e164
            updates["is_mobile_whatsapp"] = 1 if is_mobile else 0
            pitch_msg = (
                patch.last_pitch_es
                if patch.last_pitch_es is not None
                else current.last_pitch_es
            )
            updates["whatsapp_url"] = build_whatsapp_link(e164, pitch_msg) if is_mobile else None
        if patch.existing_website is not None:
            updates["existing_website"] = patch.existing_website.strip() or None
        if patch.status is not None:
            updates["status"] = patch.status
        if patch.vercel_url is not None:
            updates["vercel_url"] = patch.vercel_url.strip() or None
        if patch.notes is not None:
            updates["notes"] = patch.notes
        if patch.last_pitch_es is not None:
            updates["last_pitch_es"] = patch.last_pitch_es
            e164_val = str(updates.get("whatsapp_e164") or current.whatsapp_e164 or "")
            is_mob_val = bool(updates.get("is_mobile_whatsapp", current.is_mobile_whatsapp))
            if is_mob_val and e164_val:
                updates["whatsapp_url"] = build_whatsapp_link(e164_val, patch.last_pitch_es)
        if patch.detected_role is not None:
            updates["detected_role"] = patch.detected_role

        set_clause = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [lead_id]
        with self._lock:
            self._conn.execute(f"UPDATE leads SET {set_clause} WHERE id = ?", params)
            self._conn.commit()
        return self.get_lead(lead_id)

    def record_demo_artifacts(
        self,
        lead_id: int,
        *,
        demo_slug: str | None = None,
        demo_local_url: str | None = None,
        screenshot_desktop: str | None = None,
        screenshot_mobile: str | None = None,
        vercel_url: str | None = None,
        status: LeadStatus | None = None,
        last_pitch_es: str | None = None,
        detected_role: ContactRole | None = None,
        design_version: int | None = None,
        design_style: str | None = None,
        build_mode: BuildMode | None = None,
        design_brief: str | None = None,
    ) -> Lead | None:
        """Persist generated demo paths, screenshots, deploy URL, or copilot state."""
        current = self.get_lead(lead_id)
        if current is None:
            return None

        updates: dict[str, Any] = {"updated_at": _utc_now_iso()}
        if demo_slug is not None:
            updates["demo_slug"] = demo_slug
        if demo_local_url is not None:
            updates["demo_local_url"] = demo_local_url
        if screenshot_desktop is not None:
            updates["screenshot_desktop"] = screenshot_desktop
        if screenshot_mobile is not None:
            updates["screenshot_mobile"] = screenshot_mobile
        if vercel_url is not None:
            updates["vercel_url"] = vercel_url
        if status is not None:
            updates["status"] = status
        if last_pitch_es is not None:
            updates["last_pitch_es"] = last_pitch_es
            if current.is_mobile_whatsapp and current.whatsapp_e164:
                updates["whatsapp_url"] = build_whatsapp_link(
                    current.whatsapp_e164, last_pitch_es
                )
        if detected_role is not None:
            updates["detected_role"] = detected_role
        if design_version is not None:
            updates["design_version"] = design_version
        if design_style is not None:
            updates["design_style"] = design_style
        if build_mode is not None:
            updates["build_mode"] = build_mode
        if design_brief is not None:
            updates["design_brief"] = design_brief

        set_clause = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [lead_id]
        with self._lock:
            self._conn.execute(f"UPDATE leads SET {set_clause} WHERE id = ?", params)
            self._conn.commit()
        return self.get_lead(lead_id)

    def reclassify_autopartes_leads(self) -> int:
        """Reclassify existing auto-parts leads stored under ferreteria into autopartes."""
        updated_count = 0
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, name, sub_category FROM leads WHERE vertical = 'ferreteria'"
            ).fetchall()
            for r in rows:
                v_key, sub_cat = classify_vertical(
                    str(r["name"]), str(r["sub_category"]), ""
                )
                if v_key == "autopartes":
                    self._conn.execute(
                        "UPDATE leads SET vertical = ?, sub_category = ? WHERE id = ?",
                        ("autopartes", str(r["sub_category"]) or sub_cat, int(r["id"])),
                    )
                    updated_count += 1
            if updated_count:
                self._conn.commit()
        return updated_count

    def list_antigravity_queue(self) -> list[Lead]:
        """List leads queued for hand-crafted Antigravity web builds."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM leads WHERE build_mode = 'antigravity_queued' "
                "ORDER BY updated_at ASC"
            ).fetchall()
            return [self._row_to_lead(r) for r in rows]

    def delete_lead(self, lead_id: int) -> bool:
        """Delete a lead by ID."""
        with self._lock:
            cur = self._conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def get_stats(self) -> dict[str, Any]:
        """Compute high-level CRM KPIs across cities and pipeline stages."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN is_mobile_whatsapp = 1 THEN 1 ELSE 0 END) AS with_whatsapp,
                    SUM(
                        CASE WHEN (existing_website IS NULL OR existing_website = '')
                        AND is_mobile_whatsapp = 1 THEN 1 ELSE 0 END
                    ) AS hot_prospects,
                    SUM(
                        CASE WHEN demo_local_url IS NOT NULL AND demo_local_url != ''
                        THEN 1 ELSE 0 END
                    ) AS demos_ready,
                    SUM(
                        CASE WHEN vercel_url IS NOT NULL AND vercel_url != ''
                        THEN 1 ELSE 0 END
                    ) AS deployed_vercel,
                    SUM(CASE WHEN status = 'contactado' THEN 1 ELSE 0 END) AS contacted,
                    SUM(CASE WHEN status = 'respondio' THEN 1 ELSE 0 END) AS replied,
                    SUM(CASE WHEN status = 'cerrado' THEN 1 ELSE 0 END) AS closed,
                    SUM(
                        CASE WHEN build_mode = 'antigravity_queued' THEN 1 ELSE 0 END
                    ) AS ag_queued,
                    SUM(
                        CASE WHEN build_mode = 'antigravity_bespoke' THEN 1 ELSE 0 END
                    ) AS ag_bespoke
                FROM leads
                """
            ).fetchone()
            city_rows = self._conn.execute(
                "SELECT city, COUNT(*) AS cnt FROM leads GROUP BY city"
            ).fetchall()

        by_city: dict[str, int] = {"maracaibo": 0, "valencia": 0, "ciudad_bolivar": 0}
        for crow in city_rows:
            by_city[str(crow["city"])] = int(crow["cnt"])

        return {
            "total": int(row["total"] or 0),
            "with_whatsapp": int(row["with_whatsapp"] or 0),
            "hot_prospects": int(row["hot_prospects"] or 0),
            "demos_ready": int(row["demos_ready"] or 0),
            "deployed_vercel": int(row["deployed_vercel"] or 0),
            "contacted": int(row["contacted"] or 0),
            "replied": int(row["replied"] or 0),
            "closed": int(row["closed"] or 0),
            "antigravity_queued": int(row["ag_queued"] or 0),
            "antigravity_bespoke": int(row["ag_bespoke"] or 0),
            "by_city": by_city,
        }
