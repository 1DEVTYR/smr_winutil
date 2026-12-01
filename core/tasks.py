"""Hilos de trabajo + cola segura hacia la interfaz.

Tkinter NO es seguro entre hilos: los widgets solo se tocan desde el hilo
principal. Por eso los hilos secundarios nunca modifican la GUI directamente;
llaman a `call_soon(...)`, que mete la acción en una cola que el hilo principal
vacía cada pocos milisegundos.
"""

import queue
import threading
import traceback
from typing import Any, Callable, Optional


class TaskManager:
    def __init__(self, root, interval_ms: int = 40, on_unhandled: Optional[Callable] = None):
        self._root = root
        self._queue: "queue.Queue[tuple]" = queue.Queue()
        self._interval = interval_ms
        self._on_unhandled = on_unhandled
        self._active = 0
        self._lock = threading.Lock()
        self._running = True
        self._poll()

    @property
    def active(self) -> int:
        """Número de tareas en segundo plano que siguen ejecutándose."""
        with self._lock:
            return self._active

    def stop(self) -> None:
        self._running = False

    def call_soon(self, fn: Callable, *args: Any, **kwargs: Any) -> None:
        """Ejecuta fn(*args) en el hilo de la GUI. Se puede llamar desde cualquier hilo."""
        self._queue.put((fn, args, kwargs))

    def _poll(self) -> None:
        if not self._running:
            return
        try:
            for _ in range(300):
                fn, args, kwargs = self._queue.get_nowait()
                try:
                    fn(*args, **kwargs)
                except Exception:
                    traceback.print_exc()
        except queue.Empty:
            pass
        try:
            self._root.after(self._interval, self._poll)
        except Exception:
            self._running = False

    def run_bg(
        self,
        fn: Callable,
        *args: Any,
        on_done: Optional[Callable[[Any], None]] = None,
        on_error: Optional[Callable[[Exception, str], None]] = None,
        name: str = "worker",
    ) -> threading.Thread:
        """Ejecuta fn(*args) en un hilo secundario (daemon).

        on_done(resultado) y on_error(excepcion, traceback) se ejecutan después
        en el hilo de la GUI, así que pueden tocar widgets con seguridad.
        """

        def _wrapper() -> None:
            try:
                result = fn(*args)
            except Exception as exc:  # noqa: BLE001
                tb = traceback.format_exc()
                handler = on_error or self._on_unhandled
                if handler:
                    self.call_soon(handler, exc, tb)
                else:
                    traceback.print_exc()
            else:
                if on_done:
                    self.call_soon(on_done, result)
            finally:
                with self._lock:
                    self._active -= 1

        with self._lock:
            self._active += 1
        thread = threading.Thread(target=_wrapper, name=name, daemon=True)
        thread.start()
        return thread
