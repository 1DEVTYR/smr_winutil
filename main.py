"""SMR WinUtil - punto de entrada.

Uso normal:        python main.py
Sin pedir admin:   python main.py --no-admin   (solo para desarrollar/depurar)
"""

import os
import sys
import traceback


def _print_startup_banner() -> None:
    from core.config import APP_NAME, APP_VERSION

    logo = (
        "   #####   #     #  ######\n"
        "  #       ##   ##  #     #\n"
        "  #       # # # #  #     #\n"
        "   #####   #  #  #  ######\n"
        "        #  #     #  #  #\n"
        "        #  #     #  #   #\n"
        "   #####   #     #  #    #"
    )
    print()
    print(logo)
    print(f"  {APP_NAME.upper()}  v{APP_VERSION}")
    print("  SMR DEV  |  By Tyr")
    print("  Copyright (c) 2026. Todos los derechos reservados.")
    print("  Utilidad tecnica de aula para Windows")
    print("=" * 64)
    print("[INFO] Iniciando aplicación...")


def main() -> int:
    from core.admin import fatal_dialog, is_admin, relaunch_as_admin
    from core.config import APP_DIR, APP_NAME, IS_WINDOWS

    _print_startup_banner()
    if IS_WINDOWS and "--no-admin" not in sys.argv and not is_admin():
        print("[INFO] Solicitando permisos de administrador (UAC)...")
        if relaunch_as_admin():
            return 0
        fatal_dialog(
            APP_NAME,
            "SMR WinUtil necesita permisos de Administrador.\n\n"
            "Se canceló la elevación (UAC). Vuelve a abrir el programa y pulsa «Sí».",
        )
        return 1

    try:
        from ui.app import App
    except ImportError as exc:
        fatal_dialog(
            APP_NAME,
            f"Falta una dependencia: {exc}\n\nInstálala con:\n    pip install -r requirements.txt",
        )
        return 1

    try:
        App().mainloop()
    except Exception:  # noqa: BLE001
        log_path = os.path.join(APP_DIR, "winutil_error.log")
        try:
            with open(log_path, "w", encoding="utf-8") as handle:
                handle.write(traceback.format_exc())
        except OSError:
            pass
        fatal_dialog(APP_NAME, f"Error inesperado.\n\nDetalles en:\n{log_path}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
