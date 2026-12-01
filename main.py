"""SMR WinUtil - punto de entrada.

Uso normal:        python main.py
Sin pedir admin:   python main.py --no-admin   (solo para desarrollar/depurar)
"""

import os
import sys
import traceback


def main() -> int:
    from core.admin import fatal_dialog, is_admin, relaunch_as_admin
    from core.config import APP_DIR, APP_NAME, IS_WINDOWS

    if IS_WINDOWS and "--no-admin" not in sys.argv and not is_admin():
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
