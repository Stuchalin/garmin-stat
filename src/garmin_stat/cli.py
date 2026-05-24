"""CLI garmin-stat: auth, sync, serve."""
from __future__ import annotations

import argparse
import getpass
import logging
from datetime import date

from .config import AppConfig
from .garmin.client import GarminClient
from .runtime import Runtime

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("garmin_stat")


def _cmd_auth(_args: argparse.Namespace) -> int:
    email = input("Garmin email: ").strip()
    password = getpass.getpass("Garmin password: ")
    try:
        GarminClient.login(email, password, mfa_callback=lambda: input("MFA-код: ").strip())
    except Exception as exc:  # noqa: BLE001 — дружелюбное сообщение вместо трейсбэка
        msg = str(exc)
        if "429" in msg or "too many" in msg.lower() or "rate" in msg.lower():
            print(
                "Garmin временно ограничил вход с вашего IP (429). "
                "Подождите несколько минут и повторите `garmin-stat auth`."
            )
        else:
            print(f"Ошибка аутентификации: {exc}")
        return 1
    print("Аутентификация успешна, токены сохранены.")
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    config = AppConfig.load()
    runtime = Runtime(config)
    start = date.fromisoformat(args.start) if args.start else None
    end = date.fromisoformat(args.end) if args.end else None
    incremental = start is None  # явный диапазон => backfill
    result = runtime.run_sync(start=start, end=end, incremental=incremental)
    print(result)
    return 0 if result.get("ok", True) else 1


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .api.app import create_app
    from .scheduler import build_scheduler

    config = AppConfig.load()
    if args.host not in ("127.0.0.1", "localhost", "::1") and not config.api_token:
        logger.warning(
            "Сервер слушает %s без API_TOKEN — данные здоровья и запуск синхронизации "
            "будут открыты. Установите переменную API_TOKEN.",
            args.host,
        )
    runtime = Runtime(config)
    runtime.load_plugins()
    scheduler = build_scheduler(runtime)
    scheduler.start()
    app = create_app(runtime)
    try:
        uvicorn.run(app, host=args.host, port=args.port)
    finally:
        scheduler.shutdown(wait=False)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="garmin-stat", description="Дашборд здоровья Garmin")
    sub = parser.add_subparsers(dest="command", required=True)

    p_auth = sub.add_parser("auth", help="Аутентификация в Garmin Connect (mobile SSO, MFA)")
    p_auth.set_defaults(func=_cmd_auth)

    p_sync = sub.add_parser("sync", help="Синхронизировать данные (опц. backfill диапазона)")
    p_sync.add_argument("--start", help="Начало диапазона YYYY-MM-DD (включает backfill)")
    p_sync.add_argument("--end", help="Конец диапазона YYYY-MM-DD")
    p_sync.set_defaults(func=_cmd_sync)

    p_serve = sub.add_parser("serve", help="Запустить веб-сервер + планировщик")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
