"""Ejecución de comandos externos mostrando su salida en tiempo real.

Pensado para llamarse SIEMPRE desde un hilo secundario (ver core/tasks.py):
`run()` bloquea hasta que el proceso termina, pero va enviando cada línea al
log según llega, y nunca abre una ventana de consola negra.
"""

import codecs
import ctypes
import re
import subprocess
import threading
from typing import Callable, Optional, Sequence, Union

from .config import IS_WINDOWS

LogFn = Callable[[str, str], None]
Command = Union[str, Sequence[str]]

CANCELLED_RC = -999
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_LINE_SPLIT = re.compile(r"\r\n|\r|\n")
_SPINNER = re.compile(r"^[-\\|/]$")
_SIZE_PROGRESS = re.compile(r"^\d[\d.,]*\s*[KMG]?B\s*/\s*\d[\d.,]*\s*[KMG]?B$", re.I)


def _oem_encoding() -> str:
    """Codificación de la consola de Windows (cp850 en España)."""
    if IS_WINDOWS:
        try:
            return f"cp{ctypes.windll.kernel32.GetOEMCP()}"  # type: ignore[attr-defined]
        except Exception:
            pass
    return "cp850"


class _StreamDecoder:
    """Decodifica la salida de procesos de Windows, que mezcla codificaciones:

    - winget y PowerShell  -> UTF-8
    - ipconfig, netstat... -> página OEM (cp850)
    - sfc /scannow         -> UTF-16 LE (detectable por los bytes nulos)
    """

    def __init__(self) -> None:
        self._dec: Optional[codecs.IncrementalDecoder] = None
        self._oem = _oem_encoding()

    def decode(self, chunk: bytes) -> str:
        if self._dec is None:
            if b"\x00" in chunk:
                self._dec = codecs.getincrementaldecoder("utf-16-le")("replace")
            else:
                self._dec = codecs.getincrementaldecoder("utf-8")("strict")
        try:
            return self._dec.decode(chunk)
        except UnicodeDecodeError:
            self._dec = codecs.getincrementaldecoder(self._oem)("replace")
            return self._dec.decode(chunk)


def _kill_tree(proc: "subprocess.Popen") -> None:
    """Mata el proceso y todos sus hijos (winget lanza instaladores como hijos)."""
    try:
        if IS_WINDOWS:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_NO_WINDOW,
                timeout=15,
            )
        else:
            proc.kill()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


class CommandRunner:
    """Lanza comandos y manda su salida al log. Soporta cancelación."""

    def __init__(self, log: LogFn) -> None:
        self._log = log
        self._lock = threading.Lock()
        self._proc: Optional["subprocess.Popen"] = None
        self._cancel = threading.Event()
        self._last_blank = True

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def reset(self) -> None:
        """Llamar antes de empezar una nueva tanda de comandos."""
        self._cancel.clear()

    def cancel(self) -> None:
        """Pide cancelar: mata el proceso en curso y evita lanzar los siguientes."""
        self._cancel.set()
        with self._lock:
            proc = self._proc
        if proc is not None and proc.poll() is None:
            _kill_tree(proc)

    def run(
        self,
        cmd: Command,
        *,
        shell: bool = False,
        cwd: Optional[str] = None,
        echo: bool = True,
    ) -> int:
        """Ejecuta `cmd` y devuelve su código de salida (bloqueante)."""
        display = cmd if isinstance(cmd, str) else subprocess.list2cmdline(list(cmd))
        if self._cancel.is_set():
            return CANCELLED_RC
        if echo:
            self._log(f"> {display}", "cmd")

        try:
            proc = subprocess.Popen(
                cmd,
                shell=shell,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=_NO_WINDOW,
            )
        except FileNotFoundError:
            program = display.split()[0] if display else "?"
            self._log(f"No se encuentra el programa: {program}", "err")
            return 127
        except OSError as exc:
            self._log(f"No se pudo ejecutar el comando: {exc}", "err")
            return 126

        with self._lock:
            self._proc = proc
        if self._cancel.is_set():
            _kill_tree(proc)

        try:
            self._last_blank = True
            self._pump(proc)
            return proc.wait()
        finally:
            with self._lock:
                self._proc = None

    def _pump(self, proc: "subprocess.Popen") -> None:
        decoder = _StreamDecoder()
        pending = ""
        stream = proc.stdout
        assert stream is not None
        while True:
            chunk = stream.read1(4096)  # type: ignore[attr-defined]
            if not chunk:
                break
            pending += decoder.decode(chunk)
            hold = ""
            if pending.endswith("\r"):
                pending, hold = pending[:-1], "\r"
            parts = _LINE_SPLIT.split(pending)
            pending = parts.pop() + hold
            for line in parts:
                self._emit(line)
        if pending.strip():
            self._emit(pending)

    def _emit(self, raw_line: str) -> None:
        line = _ANSI.sub("", raw_line).rstrip()
        stripped = line.strip()
        if not stripped:
            if not self._last_blank:
                self._last_blank = True
                self._log("", "out")
            return
        if _SPINNER.match(stripped) or "█" in line or "▒" in line or _SIZE_PROGRESS.match(stripped):
            return
        self._last_blank = False
        self._log(line, "out")
