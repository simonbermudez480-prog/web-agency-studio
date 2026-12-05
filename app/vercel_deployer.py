"""Official Vercel deployment integration (REST API v13 with VERCEL_TOKEN or vercel CLI)."""

from __future__ import annotations

import asyncio
import base64
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import httpx

from app.config import read_env_setting, resolve_safe_demo_dir
from app.models import DeployResult, Lead


def _read_vercel_token(studio_root: Path) -> str:
    """Read VERCEL_TOKEN from environment or optional studio .env file."""
    return read_env_setting("VERCEL_TOKEN", studio_root)


def get_vercel_auth_status(studio_root: Path) -> dict[str, Any]:
    """Check whether VERCEL_TOKEN or an authenticated vercel CLI binary is present."""
    token = _read_vercel_token(studio_root)
    cli_path = shutil.which("vercel")
    return {
        "token_configured": bool(token),
        "cli_installed": bool(cli_path),
        "ready": bool(token or cli_path),
        "mode": "api_token" if token else ("cli" if cli_path else "plugin_signin_needed"),
    }


def _collect_demo_files(demo_dir: Path) -> list[dict[str, str]]:
    """Collect text and binary assets inside demo_dir for Vercel REST API v13 upload."""
    text_exts = {".html", ".css", ".js", ".json", ".svg"}
    binary_exts = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".ico"}
    ignored_names = {"preview_desktop.png", "preview_mobile.png", "credits.json"}
    files: list[dict[str, str]] = []

    for path in sorted(demo_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(demo_dir)
        if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
            continue
        if path.name in ignored_names:
            continue

        suffix = path.suffix.lower()
        rel_posix = rel.as_posix()
        if suffix in text_exts:
            files.append(
                {
                    "file": rel_posix,
                    "data": path.read_text(encoding="utf-8"),
                    "encoding": "utf-8",
                }
            )
        elif suffix in binary_exts:
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            files.append(
                {
                    "file": rel_posix,
                    "data": encoded,
                    "encoding": "base64",
                }
            )
    return files


def _deploy_via_cli(demo_dir: Path) -> tuple[bool, str, str | None]:
    """Run official vercel CLI deploy inside demo_dir and extract live HTTPS URL."""
    vercel_bin = shutil.which("vercel")
    if not vercel_bin:
        return False, "CLI de Vercel no instalado.", None

    proc = subprocess.run(
        [vercel_bin, "deploy", "--prod", "--yes"],
        cwd=str(demo_dir),
        capture_output=True,
        text=True,
        timeout=90,
    )
    combined = f"{proc.stdout}\n{proc.stderr}"
    if proc.returncode != 0:
        low = combined.lower()
        if "login" in low or "token" in low or "credentials" in low:
            return False, "auth_required", None
        return False, f"Vercel CLI falló: {combined.strip()[:260]}", None

    urls = re.findall(r"https://[a-zA-Z0-9.-]+\.vercel\.app", proc.stdout)
    if urls:
        return True, "Publicado en producción vía Vercel CLI.", urls[-1]
    return False, f"No se detectó URL en la salida de Vercel: {proc.stdout[:180]}", None


def _pick_public_vercel_host(data: dict[str, Any], project_name: str) -> str:
    """Prefer clean public production alias (e.g. `<project>.vercel.app`) over scoped URLs."""
    expected_prod = f"{project_name}.vercel.app"
    aliases = data.get("alias")
    clean_aliases: list[str] = []
    if isinstance(aliases, list):
        clean_aliases = [
            str(a).strip()
            for a in aliases
            if isinstance(a, str) and str(a).strip().endswith(".vercel.app")
        ]
    if expected_prod in clean_aliases:
        return expected_prod
    non_team_aliases = [a for a in clean_aliases if "-projects.vercel.app" not in a]
    if non_team_aliases:
        return min(non_team_aliases, key=len)
    if clean_aliases:
        return min(clean_aliases, key=len)
    return str(data.get("url") or "").strip()


async def deploy_demo_to_vercel(
    lead: Lead,
    generated_root: Path,
    studio_root: Path,
) -> DeployResult:
    """Publish a generated demo directory via official Vercel REST API v13 or Vercel CLI."""
    if not lead.demo_slug:
        return DeployResult(
            ok=False,
            status="demo_missing",
            message="Genera primero la web demo antes de publicar en Vercel.",
            lead=lead,
        )

    try:
        demo_dir = resolve_safe_demo_dir(generated_root, lead.demo_slug)
    except ValueError:
        return DeployResult(
            ok=False,
            status="error",
            message="Slug de demo inválido.",
            lead=lead,
        )
    if not (demo_dir / "index.html").exists():
        return DeployResult(
            ok=False,
            status="demo_missing",
            message="No se encontró index.html en el demo del negocio.",
            lead=lead,
        )

    token = _read_vercel_token(studio_root)
    if token:
        raw_name = f"demo-{lead.demo_slug}".lower()
        project_name = re.sub(r"[^a-z0-9-]+", "-", raw_name).strip("-")[:60] or f"demo-{lead.id}"
        payload = {
            "name": project_name,
            "files": _collect_demo_files(demo_dir),
            "target": "production",
            "projectSettings": {"framework": None},
        }
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    "https://api.vercel.com/v13/deployments",
                    headers=headers,
                    json=payload,
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    dep_id = str(data.get("id") or data.get("uid") or "").strip()
                    ready_state = str(data.get("readyState") or "").upper()
                    if dep_id and ready_state not in ("READY", "ERROR", "CANCELED"):
                        for _ in range(20):
                            await asyncio.sleep(1.0)
                            poll = await client.get(
                                f"https://api.vercel.com/v13/deployments/{dep_id}",
                                headers={"Authorization": f"Bearer {token}"},
                            )
                            if poll.status_code == 200:
                                data = poll.json()
                                ready_state = str(data.get("readyState") or "").upper()
                                if ready_state in ("READY", "ERROR", "CANCELED"):
                                    break

                    if ready_state in ("ERROR", "CANCELED"):
                        err_msg = str(data.get("errorMessage") or ready_state)
                        return DeployResult(
                            ok=False,
                            status="error",
                            message=f"Vercel reportó estado {ready_state}: {err_msg[:180]}",
                            lead=lead,
                        )

                    chosen_host = _pick_public_vercel_host(data, project_name)
                    live_url = (
                        f"https://{chosen_host}"
                        if chosen_host and not chosen_host.startswith("http")
                        else chosen_host
                    )
                    if live_url:
                        return DeployResult(
                            ok=True,
                            status="deployed",
                            message="Demo publicado en Vercel en producción.",
                            vercel_url=live_url,
                            lead=lead,
                        )
            if resp.status_code in (401, 403):
                return DeployResult(
                    ok=False,
                    status="auth_required",
                    message=(
                        "VERCEL_TOKEN inválido o vencido. Inicia sesión en el plugin "
                        "de Vercel en Antigravity."
                    ),
                    lead=lead,
                )
            return DeployResult(
                ok=False,
                status="error",
                message=f"Vercel API respondió HTTP {resp.status_code}: {resp.text[:200]}",
                lead=lead,
            )
        except httpx.HTTPError as exc:
            return DeployResult(
                ok=False,
                status="error",
                message=f"Error de red enviando a Vercel: {type(exc).__name__}",
                lead=lead,
            )

    if shutil.which("vercel"):
        cli_ok, cli_msg, cli_url = await asyncio.to_thread(_deploy_via_cli, demo_dir)
        if cli_ok and cli_url:
            return DeployResult(
                ok=True,
                status="deployed",
                message=cli_msg,
                vercel_url=cli_url,
                lead=lead,
            )
        if cli_msg == "auth_required":
            return DeployResult(
                ok=False,
                status="auth_required",
                message=(
                    "Tu sesión de Vercel aún no está activa. Conéctala desde la tarjeta "
                    "de Vercel en Antigravity o ejecuta `vercel login`."
                ),
                lead=lead,
            )
        return DeployResult(ok=False, status="error", message=cli_msg, lead=lead)

    return DeployResult(
        ok=False,
        status="auth_required",
        message=(
            "Conecta tu cuenta de Vercel desde la tarjeta del plugin en Antigravity "
            "o agrega VERCEL_TOKEN en web-agency-studio/.env para publicar con 1 clic."
        ),
        lead=lead,
    )
