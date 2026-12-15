#!/usr/bin/env python3
"""Lightweight single-container process supervisor for Company Ops.

Runs the operational processes side-by-side inside one container (ideal for
single-Dockerfile PaaS deployments such as Coolify) while keeping each process
isolated at the OS level:

- web    (required): Gunicorn WSGI server on 0.0.0.0:8000
- worker (optional): Celery worker (enabled when CELERY_BROKER_URL is set)
- beat   (optional): Celery beat scheduler (enabled when CELERY_BROKER_URL is set)
- bot    (optional): Discord gateway bot (enabled when DISCORD_BOT_TOKEN is set)

Any service can be toggled individually with RUN_WORKER, RUN_BEAT, and RUN_BOT
(true/false). Auxiliary services auto-restart with exponential backoff without
taking down the web dashboard; if `web` exits, the whole container stops cleanly
so the orchestrator can restart it.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field


def _log(message: str) -> None:
    print(f"[stack] {message}", flush=True)


def _bool_env(name: str, default: bool = True, env: dict[str, str] | None = None) -> bool:
    source = os.environ if env is None else env
    raw = (source.get(name) or "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int, minimum: int = 1, env: dict[str, str] | None = None) -> int:
    source = os.environ if env is None else env
    raw = (source.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(int(raw), minimum)
    except ValueError:
        return default


@dataclass
class ManagedProcess:
    name: str
    cmd: list[str]
    critical: bool = False
    proc: subprocess.Popen[bytes] | None = None
    started_at: float = 0.0
    restart_at: float = 0.0
    backoff_seconds: float = 2.0
    max_backoff: float = 60.0
    env: dict[str, str] = field(default_factory=dict)

    def start(self) -> None:
        _log(f"starting {self.name}: {' '.join(self.cmd)}")
        self.proc = subprocess.Popen(self.cmd, env=self.env or None)
        self.started_at = time.monotonic()
        self.restart_at = 0.0


def build_process_specs(env: dict[str, str] | None = None) -> list[ManagedProcess]:
    source_env = dict(os.environ if env is None else env)
    # Prevent empty GUNICORN_CMD_ARGS="" from interfering with gunicorn arg parsing.
    if not (source_env.get("GUNICORN_CMD_ARGS") or "").strip():
        source_env.pop("GUNICORN_CMD_ARGS", None)

    broker_url = (source_env.get("CELERY_BROKER_URL") or "").strip()
    discord_token = (source_env.get("DISCORD_BOT_TOKEN") or "").strip()
    concurrency = _int_env("CELERY_CONCURRENCY", default=2, minimum=1, env=source_env)

    specs: list[ManagedProcess] = [
        ManagedProcess(
            name="web",
            critical=True,
            env=source_env,
            cmd=[
                "gunicorn",
                "config.wsgi:application",
                "--bind",
                "0.0.0.0:8000",
                "--worker-class",
                "gthread",
                "--workers",
                str(_int_env("GUNICORN_WORKERS", default=2, minimum=1, env=source_env)),
                "--threads",
                str(_int_env("GUNICORN_THREADS", default=4, minimum=1, env=source_env)),
                "--worker-tmp-dir",
                "/dev/shm",
                "--no-control-socket",
                "--timeout",
                "30",
                "--graceful-timeout",
                "30",
                "--keep-alive",
                "5",
                "--max-requests",
                "1000",
                "--max-requests-jitter",
                "100",
                "--access-logfile",
                "-",
                "--error-logfile",
                "-",
            ],
        )
    ]

    if _bool_env("RUN_WORKER", default=True, env=source_env):
        if broker_url:
            specs.append(
                ManagedProcess(
                    name="worker",
                    env=source_env,
                    cmd=[
                        "celery",
                        "-A",
                        "config",
                        "worker",
                        "--loglevel=info",
                        f"--concurrency={concurrency}",
                        "--max-tasks-per-child=500",
                    ],
                )
            )
        else:
            _log("skipping worker (CELERY_BROKER_URL not set)")

    if _bool_env("RUN_BEAT", default=True, env=source_env):
        if broker_url:
            specs.append(
                ManagedProcess(
                    name="beat",
                    env=source_env,
                    cmd=[
                        "celery",
                        "-A",
                        "config",
                        "beat",
                        "--loglevel=info",
                        "--schedule=/tmp/celerybeat-schedule",
                    ],
                )
            )
        else:
            _log("skipping beat (CELERY_BROKER_URL not set)")

    if _bool_env("RUN_BOT", default=True, env=source_env):
        if discord_token:
            specs.append(
                ManagedProcess(
                    name="bot",
                    env=source_env,
                    cmd=["python", "manage.py", "run_discord_bot"],
                )
            )
        else:
            _log("skipping bot (DISCORD_BOT_TOKEN not set)")

    return specs


def _terminate_all(processes: list[ManagedProcess], grace_seconds: float = 25.0) -> None:
    for item in processes:
        if item.proc is not None and item.proc.poll() is None:
            _log(f"stopping {item.name} (pid={item.proc.pid})")
            try:
                item.proc.terminate()
            except ProcessLookupError:
                pass

    deadline = time.monotonic() + grace_seconds
    while time.monotonic() < deadline:
        if all(item.proc is None or item.proc.poll() is not None for item in processes):
            return
        time.sleep(0.2)

    for item in processes:
        if item.proc is not None and item.proc.poll() is None:
            _log(f"killing unresponsive {item.name} (pid={item.proc.pid})")
            try:
                item.proc.kill()
            except ProcessLookupError:
                pass


def main() -> int:
    stop_requested = False

    def _handle_signal(signum: int, _frame: object) -> None:
        nonlocal stop_requested
        if not stop_requested:
            _log(f"received signal {signum}; shutting down stack")
            stop_requested = True

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    processes = build_process_specs()
    for item in processes:
        item.start()

    exit_code = 0
    try:
        while not stop_requested:
            now = time.monotonic()
            for item in processes:
                if item.proc is not None:
                    rc = item.proc.poll()
                    if rc is not None:
                        uptime = now - item.started_at
                        item.proc = None
                        if item.critical:
                            _log(f"critical service '{item.name}' exited with code {rc}")
                            exit_code = rc if rc != 0 else 1
                            stop_requested = True
                            break
                        if uptime >= 60.0:
                            item.backoff_seconds = 2.0
                        _log(
                            f"service '{item.name}' exited with code {rc}; "
                            f"restarting in {item.backoff_seconds:.0f}s"
                        )
                        item.restart_at = now + item.backoff_seconds
                        item.backoff_seconds = min(item.backoff_seconds * 2.0, item.max_backoff)
                elif item.restart_at and now >= item.restart_at:
                    item.start()
            if not stop_requested:
                time.sleep(0.5)
    finally:
        _terminate_all(processes)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
