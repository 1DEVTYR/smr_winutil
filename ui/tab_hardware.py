"""Inventario técnico detallado de CPU, placa, RAM, GPU, discos y sistema."""

import html
import json
import platform
import socket
import subprocess
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk
import psutil

from core.config import APP_DIR, APP_NAME, COLORS
from .base_tab import BaseTab


_CIM_COMMAND = r"""
$ErrorActionPreference = 'Stop'
$cs = Get-CimInstance Win32_ComputerSystem
$cpu = @(Get-CimInstance Win32_Processor | Select-Object Name,Manufacturer,NumberOfCores,
 NumberOfLogicalProcessors,MaxClockSpeed,CurrentClockSpeed,L2CacheSize,L3CacheSize,
 AddressWidth,DataWidth,VirtualizationFirmwareEnabled)
$board = Get-CimInstance Win32_BaseBoard
$bios = Get-CimInstance Win32_BIOS
$memory = @(Get-CimInstance Win32_PhysicalMemory | Select-Object Manufacturer,PartNumber,
 Capacity,Speed,ConfiguredClockSpeed,FormFactor,DeviceLocator)
$gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name,VideoProcessor,
 DriverVersion,AdapterRAM,CurrentHorizontalResolution,CurrentVerticalResolution)
$drives = @(Get-CimInstance Win32_DiskDrive | Select-Object Model,InterfaceType,MediaType,
 Size,FirmwareRevision,Partitions)
[pscustomobject]@{
 Computer = [pscustomobject]@{Manufacturer=$cs.Manufacturer;Model=$cs.Model}
 CPU = $cpu
 Board = [pscustomobject]@{Manufacturer=$board.Manufacturer;Product=$board.Product;
  Version=$board.Version}
 BIOS = [pscustomobject]@{Manufacturer=$bios.Manufacturer;Version=$bios.SMBIOSBIOSVersion;
   ReleaseDate=if($bios.ReleaseDate){$bios.ReleaseDate.ToString('yyyy-MM-dd')}}
 MemoryModules = $memory
 GPU = $gpu
 PhysicalDisks = $drives
} | ConvertTo-Json -Depth 5 -Compress
"""

_SECTIONS = (
    "Resumen",
    "CPU",
    "Placa y BIOS",
    "Memoria",
    "Gráficos",
    "Almacenamiento",
    "Sistema y red",
)


class HardwareTab(BaseTab):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._report = {}
        self._loading = False
        self._metric_values = {}
        self._metric_bars = {}
        self._detail_boxes = {}
        self._overview_cards = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        header = self.make_header(
            "Hardware · Inventario Técnico",
            "Ficha detallada estilo CPU-Z · identificación, frecuencias, módulos, controladores y unidades.",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        buttons = ctk.CTkFrame(header, fg_color="transparent")
        buttons.grid(row=0, column=1, rowspan=2, sticky="e")
        self._refresh_button = ctk.CTkButton(
            buttons, text="Actualizar", command=self.refresh,
        )
        self._refresh_button.pack(side="left", padx=4)
        ctk.CTkButton(
            buttons, text="Exportar HTML", fg_color=COLORS["bg_card_hover"],
            command=self.export_html,
        ).pack(side="left", padx=4)

        metrics = ctk.CTkFrame(self, fg_color="transparent")
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for column in range(4):
            metrics.grid_columnconfigure(column, weight=1, uniform="metrics")
        self._add_metric(metrics, 0, "USO CPU")
        self._add_metric(metrics, 1, "FRECUENCIA")
        self._add_metric(metrics, 2, "MEMORIA RAM")
        self._add_metric(metrics, 3, "PROCESADORES LÓGICOS")

        self._tabs = ctk.CTkTabview(self, fg_color=COLORS["bg_card"])
        self._tabs.grid(row=2, column=0, sticky="nsew")
        for section in _SECTIONS:
            page = self._tabs.add(section)
            if section == "Resumen":
                page.grid_columnconfigure(0, weight=1)
                page.grid_rowconfigure(0, weight=1)
                overview = ctk.CTkScrollableFrame(
                    page, fg_color="transparent", corner_radius=0,
                )
                overview.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)
                for column in range(2):
                    overview.grid_columnconfigure(column, weight=1, uniform="overview")
                for row in range(3):
                    overview.grid_rowconfigure(row, minsize=152)
                cards = (
                    ("cpu", "PROCESADOR"),
                    ("memory", "MEMORIA RAM"),
                    ("gpu", "GRÁFICOS"),
                    ("board", "PLACA BASE Y BIOS"),
                    ("storage", "ALMACENAMIENTO"),
                    ("system", "SISTEMA Y RED"),
                )
                for index, (key, title) in enumerate(cards):
                    row, column = divmod(index, 2)
                    card = ctk.CTkFrame(
                        overview,
                        fg_color=COLORS["bg_card_hover"], corner_radius=10,
                    )
                    card.grid(
                        row=row, column=column, sticky="nsew", padx=7, pady=7,
                    )
                    ctk.CTkLabel(
                        card, text=title, anchor="w",
                        font=ctk.CTkFont(size=10, weight="bold"),
                        text_color=COLORS["accent"],
                    ).pack(fill="x", padx=13, pady=(12, 4))
                    primary = ctk.CTkLabel(
                        card, text="Recopilando…", anchor="w", justify="left",
                        wraplength=360,
                        font=ctk.CTkFont(size=14, weight="bold"),
                        text_color=COLORS["text"],
                    )
                    primary.pack(fill="x", padx=13, pady=(0, 3))
                    details = ctk.CTkLabel(
                        card, text="", anchor="w", justify="left", wraplength=360,
                        font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"],
                    )
                    details.pack(fill="x", padx=13, pady=(0, 10))
                    self._overview_cards[key] = (primary, details)
                continue
            page.grid_columnconfigure(0, weight=1)
            page.grid_rowconfigure(0, weight=1)
            textbox = ctk.CTkTextbox(page, wrap="word", fg_color=COLORS["bg_console"])
            textbox.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
            textbox.configure(state="disabled")
            self._detail_boxes[section] = textbox
        self.refresh()

    def _add_metric(self, parent, column, title):
        card = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        card.grid(row=0, column=column, sticky="ew", padx=4)
        ctk.CTkLabel(
            card, text=title, anchor="w",
            font=ctk.CTkFont(size=10, weight="bold"), text_color=COLORS["text_dim"],
        ).pack(fill="x", padx=12, pady=(10, 2))
        value = ctk.CTkLabel(
            card, text="—", anchor="w",
            font=ctk.CTkFont(size=18, weight="bold"), text_color=COLORS["text"],
        )
        value.pack(fill="x", padx=12)
        bar = ctk.CTkProgressBar(
            card, height=6, progress_color=COLORS["accent"], fg_color=COLORS["border"],
        )
        bar.set(0)
        bar.pack(fill="x", padx=12, pady=(8, 10))
        self._metric_values[title] = value
        self._metric_bars[title] = bar

    def refresh(self):
        if self._loading:
            return
        self._loading = True
        self._refresh_button.configure(state="disabled")
        self.app.tasks.run_bg(
            self._collect_report,
            on_done=self._show_report,
            on_error=self._on_error,
            name="hardware-inventory",
        )

    @staticmethod
    def _as_list(value):
        if value is None:
            return []
        return value if isinstance(value, list) else [value]

    def _collect_report(self):
        cpu_usage = psutil.cpu_percent(interval=0.35, percpu=True)
        cpu_frequency = psutil.cpu_freq()
        memory = psutil.virtual_memory()
        partitions = []
        for partition in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except (PermissionError, OSError):
                continue
            partitions.append({
                "device": partition.device or partition.mountpoint,
                "mountpoint": partition.mountpoint,
                "filesystem": partition.fstype or "N/D",
                "total_gb": round(usage.total / (1024 ** 3), 2),
                "free_gb": round(usage.free / (1024 ** 3), 2),
                "used_percent": usage.percent,
            })

        interface_stats = psutil.net_if_stats()
        data = {
            "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
            "hostname": socket.gethostname(),
            "os": f"{platform.system()} {platform.release()} · {platform.version()}",
            "architecture": platform.machine(),
            "python_bits": platform.architecture()[0],
            "cpu_name": "No disponible",
            "physical_cores": psutil.cpu_count(logical=False) or 0,
            "logical_processors": psutil.cpu_count(logical=True) or 0,
            "cpu_usage": cpu_usage,
            "cpu_frequency_mhz": cpu_frequency.current if cpu_frequency else None,
            "cpu_max_frequency_mhz": cpu_frequency.max if cpu_frequency else None,
            "ram_total_gb": round(memory.total / (1024 ** 3), 2),
            "ram_available_gb": round(memory.available / (1024 ** 3), 2),
            "ram_used_percent": memory.percent,
            "partitions": partitions,
            "adapters": [
                {
                    "name": name,
                    "active": bool(interface_stats.get(name) and interface_stats[name].isup),
                    "speed_mbps": interface_stats[name].speed if name in interface_stats else 0,
                    "addresses": [address.address for address in addresses],
                }
                for name, addresses in psutil.net_if_addrs().items()
            ],
            "uptime_hours": round((datetime.now().timestamp() - psutil.boot_time()) / 3600, 1),
        }

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", _CIM_COMMAND],
                capture_output=True, text=True, timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode == 0 and result.stdout.strip():
                cim = json.loads(result.stdout)
                data["computer"] = cim.get("Computer") or {}
                data["cpu"] = self._as_list(cim.get("CPU"))
                if data["cpu"]:
                    data["cpu_name"] = data["cpu"][0].get("Name") or data["cpu_name"]
                data["board"] = cim.get("Board") or {}
                data["bios"] = cim.get("BIOS") or {}
                data["memory_modules"] = self._as_list(cim.get("MemoryModules"))
                data["gpu"] = self._as_list(cim.get("GPU"))
                data["physical_disks"] = self._as_list(cim.get("PhysicalDisks"))
            else:
                data["cim_error"] = (result.stderr or "WMI/CIM no devolvió datos.").strip()
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
            data["cim_error"] = str(exc)
        return data

    def _show_report(self, report):
        self._loading = False
        self._refresh_button.configure(state="normal")
        self._report = report
        self._update_metrics(report)
        self._update_overview(report)
        for section, text in self._format_sections(report).items():
            if section == "Resumen":
                continue
            box = self._detail_boxes[section]
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.insert("1.0", text)
            box.configure(state="disabled")

    def _update_metrics(self, report):
        usage = report["cpu_usage"]
        cpu_percent = sum(usage) / len(usage) if usage else 0
        frequency = report.get("cpu_frequency_mhz")
        metrics = (
            ("USO CPU", f"{cpu_percent:.0f}%", cpu_percent / 100),
            ("FRECUENCIA", f"{frequency:.0f} MHz" if frequency else "N/D", 0.6),
            ("MEMORIA RAM", f"{report['ram_used_percent']:.0f}%", report["ram_used_percent"] / 100),
            ("PROCESADORES LÓGICOS", str(report["logical_processors"]), 1),
        )
        for title, value, fraction in metrics:
            self._metric_values[title].configure(text=value)
            self._metric_bars[title].set(max(0, min(1, fraction)))

    def _update_overview(self, report):
        cpus = report.get("cpu") or []
        cpu = cpus[0] if cpus else {}
        graphics = report.get("gpu") or []
        gpu = graphics[0] if graphics else {}
        board = report.get("board") or {}
        bios = report.get("bios") or {}
        memory_modules = report.get("memory_modules") or []
        partitions = report.get("partitions") or []
        physical_disks = report.get("physical_disks") or []
        adapters = report.get("adapters") or []
        frequency = report.get("cpu_frequency_mhz")

        values = {
            "cpu": (
                cpu.get("Name") or report.get("cpu_name") or "No disponible",
                f"{report.get('physical_cores', 0)} núcleos · "
                f"{report.get('logical_processors', 0)} procesadores lógicos · "
                f"{frequency:.0f} MHz" if frequency else
                f"{report.get('physical_cores', 0)} núcleos · "
                f"{report.get('logical_processors', 0)} procesadores lógicos",
            ),
            "memory": (
                f"{report.get('ram_total_gb', 0):.2f} GB instalados",
                f"{report.get('ram_available_gb', 0):.2f} GB disponibles · "
                f"{report.get('ram_used_percent', 0):.0f}% en uso · "
                f"{len(memory_modules)} módulos físicos",
            ),
            "gpu": (
                gpu.get("Name") or "No se detectó GPU",
                f"{len(graphics)} adaptadores · "
                f"Controlador {gpu.get('DriverVersion') or 'N/D'}",
            ),
            "board": (
                board.get("Product") or
                (report.get("computer") or {}).get("Model") or "No disponible",
                f"{board.get('Manufacturer') or (report.get('computer') or {}).get('Manufacturer') or 'Fabricante N/D'} · "
                f"BIOS {bios.get('SMBIOSBIOSVersion') or bios.get('Version') or 'N/D'}",
            ),
            "storage": (
                f"{len(physical_disks)} discos físicos · {len(partitions)} volúmenes",
                f"{sum(item.get('total_gb', 0) for item in partitions):.1f} GB detectados · "
                f"{sum(item.get('free_gb', 0) for item in partitions):.1f} GB libres",
            ),
            "system": (
                report.get("hostname") or "Equipo",
                f"{report.get('os', 'Windows N/D')} · "
                f"{report.get('uptime_hours', 0):.1f} h encendido · "
                f"{sum(bool(item.get('active')) for item in adapters)} adaptadores activos",
            ),
        }
        for key, (primary, details) in self._overview_cards.items():
            value, description = values[key]
            primary.configure(text=value)
            details.configure(text=description)

    def _format_sections(self, report):
        cpus = report.get("cpu") or []
        cpu = cpus[0] if cpus else {}
        computer = report.get("computer") or {}
        board = report.get("board") or {}
        bios = report.get("bios") or {}
        cpu_lines = [
            "PROCESADOR",
            f"Nombre: {cpu.get('Name') or report['cpu_name']}",
            f"Fabricante: {cpu.get('Manufacturer') or 'N/D'}",
            f"Núcleos físicos: {cpu.get('NumberOfCores') or report['physical_cores']}",
            f"Hilos lógicos: {cpu.get('NumberOfLogicalProcessors') or report['logical_processors']}",
            f"Frecuencia actual: {report.get('cpu_frequency_mhz') or cpu.get('CurrentClockSpeed') or 'N/D'} MHz",
            f"Frecuencia máxima: {report.get('cpu_max_frequency_mhz') or cpu.get('MaxClockSpeed') or 'N/D'} MHz",
            f"Caché L2: {self._cache_size(cpu.get('L2CacheSize'))}",
            f"Caché L3: {self._cache_size(cpu.get('L3CacheSize'))}",
            f"Virtualización firmware: {self._yes_no(cpu.get('VirtualizationFirmwareEnabled'))}",
            "",
            "USO POR PROCESADOR LÓGICO",
        ]
        cpu_lines.extend(
            f"CPU lógico {index:02d}: {percent:.0f}%"
            for index, percent in enumerate(report["cpu_usage"])
        )
        cpu_lines.extend([
            "",
            "Temperatura y voltaje: el sensor no se expone de forma uniforme en este equipo.",
        ])

        board_lines = [
            "PLACA BASE",
            f"Fabricante: {board.get('Manufacturer') or computer.get('Manufacturer') or 'N/D'}",
            f"Producto/modelo: {board.get('Product') or computer.get('Model') or 'N/D'}",
            f"Versión: {board.get('Version') or 'N/D'}",
            "",
            "BIOS / UEFI",
            f"Fabricante: {bios.get('Manufacturer') or 'N/D'}",
            f"Versión: {bios.get('Version') or 'N/D'}",
            f"Fecha: {bios.get('ReleaseDate') or 'N/D'}",
        ]

        memory_lines = [
            f"RAM total detectada: {report['ram_total_gb']:.2f} GB",
            f"RAM disponible: {report['ram_available_gb']:.2f} GB",
            f"Uso actual: {report['ram_used_percent']:.1f}%",
            "",
            "MÓDULOS FÍSICOS",
        ]
        modules = report.get("memory_modules") or []
        if modules:
            for index, module in enumerate(modules, start=1):
                capacity = int(module.get("Capacity") or 0) / (1024 ** 3)
                memory_lines.extend([
                    f"Módulo {index}: {module.get('DeviceLocator') or 'Ranura N/D'}",
                    f"  Capacidad: {capacity:.2f} GB · Fabricante: {module.get('Manufacturer') or 'N/D'}",
                    f"  Velocidad: {module.get('ConfiguredClockSpeed') or module.get('Speed') or 'N/D'} MHz",
                    f"  Referencia: {str(module.get('PartNumber') or 'N/D').strip()}",
                ])
        else:
            memory_lines.append("No se pudieron leer los módulos con CIM.")

        gpu_lines = []
        graphics = report.get("gpu") or []
        for index, gpu in enumerate(graphics, start=1):
            ram_bytes = int(gpu.get("AdapterRAM") or 0)
            resolution = (
                f"{gpu.get('CurrentHorizontalResolution')} × {gpu.get('CurrentVerticalResolution')}"
                if gpu.get("CurrentHorizontalResolution") and gpu.get("CurrentVerticalResolution")
                else "N/D"
            )
            gpu_lines.extend([
                f"ADAPTADOR GRÁFICO {index}",
                f"Modelo: {gpu.get('Name') or 'N/D'}",
                f"Procesador gráfico: {gpu.get('VideoProcessor') or 'N/D'}",
                f"Controlador: {gpu.get('DriverVersion') or 'N/D'}",
                f"Memoria informada por Windows: {ram_bytes / (1024 ** 3):.2f} GB",
                f"Resolución actual: {resolution}",
                "",
            ])
        if not gpu_lines:
            gpu_lines = ["No se pudo consultar la información de GPU."]

        storage_lines = ["UNIDADES FÍSICAS"]
        for disk in report.get("physical_disks") or []:
            size_gb = int(disk.get("Size") or 0) / (1024 ** 3)
            storage_lines.append(
                f"{disk.get('Model') or 'Disco N/D'} · {size_gb:.1f} GB · "
                f"{disk.get('InterfaceType') or 'Interfaz N/D'} · "
                f"{disk.get('MediaType') or 'Tipo N/D'}"
            )
        storage_lines.extend(["", "VOLÚMENES"])
        for partition in report["partitions"]:
            storage_lines.append(
                f"{partition['device']} ({partition['mountpoint']}) · {partition['filesystem']} · "
                f"{partition['total_gb']:.1f} GB · {partition['free_gb']:.1f} GB libres · "
                f"{partition['used_percent']:.0f}% usado"
            )
        if len(storage_lines) == 2:
            storage_lines.append("No se detectaron unidades accesibles.")

        network_lines = [
            "SISTEMA OPERATIVO",
            f"Equipo: {report['hostname']}",
            f"Windows: {report['os']}",
            f"Arquitectura: {report['architecture']} · proceso Python {report['python_bits']}",
            f"Tiempo encendido: {report['uptime_hours']} horas",
            "",
            "ADAPTADORES DE RED",
        ]
        for adapter in report["adapters"]:
            network_lines.append(
                f"{adapter['name']} · {'Activo' if adapter['active'] else 'Inactivo'} · "
                f"{adapter['speed_mbps'] or 'N/D'} Mbps · {', '.join(adapter['addresses']) or 'sin IP'}"
            )
        if report.get("cim_error"):
            network_lines.extend(["", f"Nota CIM: {report['cim_error']}"])

        return {
            "Resumen": self._format_summary(report),
            "CPU": "\n".join(cpu_lines),
            "Placa y BIOS": "\n".join(board_lines),
            "Memoria": "\n".join(memory_lines),
            "Gráficos": "\n".join(gpu_lines),
            "Almacenamiento": "\n".join(storage_lines),
            "Sistema y red": "\n".join(network_lines),
        }

    @staticmethod
    def _format_summary(report):
        cpu = (report.get("cpu") or [{}])[0]
        gpu = (report.get("gpu") or [{}])[0]
        board = report.get("board") or {}
        partitions = report.get("partitions") or []
        return "\n".join([
            f"Equipo: {report.get('hostname') or 'N/D'}",
            f"Procesador: {cpu.get('Name') or report.get('cpu_name') or 'N/D'}",
            f"Memoria RAM: {report.get('ram_total_gb', 0):.2f} GB",
            f"Gráficos: {gpu.get('Name') or 'N/D'}",
            f"Placa base: {board.get('Product') or 'N/D'}",
            f"Volúmenes: {len(partitions)} · "
            f"{sum(item.get('total_gb', 0) for item in partitions):.1f} GB",
            f"Sistema operativo: {report.get('os') or 'N/D'}",
        ])

    @staticmethod
    def _cache_size(value):
        if not value:
            return "N/D"
        return f"{int(value)} KB"

    @staticmethod
    def _yes_no(value):
        if value is None:
            return "N/D"
        return "Sí" if value else "No"

    def export_html(self):
        if not self._report:
            messagebox.showinfo(APP_NAME, "Actualiza primero el inventario.", parent=self)
            return
        report = self._report
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Exportar informe de hardware",
            initialdir=APP_DIR,
            initialfile=f"Hardware_{report['hostname']}_{datetime.now():%Y%m%d_%H%M}.html",
            defaultextension=".html",
            filetypes=[("Informe HTML", "*.html")],
        )
        if not path:
            return
        sections = self._format_sections(report)
        content = "".join(
            f"<section><h2>{html.escape(title)}</h2><pre>{html.escape(text)}</pre></section>"
            for title, text in sections.items()
        )
        document = f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hardware · {html.escape(report['hostname'])}</title>
<style>body{{margin:30px;background:#0d1117;color:#e6edf3;font:15px Segoe UI,sans-serif}}
h1{{color:#54d6ee}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:14px}}
section{{background:#161d27;border:1px solid #263746;border-radius:12px;padding:18px}}
h2{{font-size:16px;color:#54d6ee}}pre{{white-space:pre-wrap;line-height:1.6;font:13px Consolas,monospace}}
.muted{{color:#98aab6}}</style><h1>Inventario Hardware · CPU-Z style</h1>
<p class="muted">{html.escape(report['hostname'])} · {html.escape(report['generated'])}</p>
<div class="grid">{content}</div></html>"""
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write(document)
            self.app.log(f"Informe HTML exportado: {path}", "ok")
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"No se pudo exportar el informe:\n{exc}", parent=self)

    def _on_error(self, exc, _traceback):
        self._loading = False
        self._refresh_button.configure(state="normal")
        self.app.log(f"No se pudo recopilar el inventario: {exc}", "err")
        for box in self._detail_boxes.values():
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.insert("1.0", f"No se pudo recopilar el inventario:\n{exc}")
            box.configure(state="disabled")
