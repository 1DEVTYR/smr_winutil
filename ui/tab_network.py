"""Pestaña de auditoría de red: inventario, Wi-Fi, escaneo y tráfico."""

import base64
import hashlib
import http.client
import ipaddress
import json
import math
import os
import re
import socket
import ssl
import subprocess
import threading
import time
import webbrowser
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tkinter import filedialog, messagebox
from urllib.parse import parse_qs, urlsplit

import psutil
import customtkinter as ctk

from core.config import APP_NAME, APP_DIR, COLORS

from .base_tab import BaseTab


COMMON_PORTS = (21, 22, 25, 53, 80, 110, 135, 139, 443, 445, 3389, 8080)
RATE_LIMITS = {"/api/data": 30, "/api/owasp": 6}


class LocalRateLimiter:
    def __init__(self, window_seconds=60):
        self.window_seconds = window_seconds
        self._requests = {}
        self._lock = threading.Lock()

    def check(self, key, limit, now=None):
        if not isinstance(limit, int) or limit < 1:
            raise ValueError("El límite debe ser un entero positivo.")
        current = time.monotonic() if now is None else now
        with self._lock:
            requests = self._requests.setdefault(key, deque())
            while requests and current - requests[0] >= self.window_seconds:
                requests.popleft()
            allowed = len(requests) < limit
            if allowed:
                requests.append(current)
            reset = (
                max(1, math.ceil(self.window_seconds - (current - requests[0])))
                if requests else 0
            )
            if not requests:
                self._requests.pop(key, None)
            return {
                "allowed": allowed,
                "limit": limit,
                "remaining": max(0, limit - len(requests)),
                "reset": reset,
            }


_NETWORK_RATE_LIMITER = LocalRateLimiter()


def audit_local_web_service(port, scheme="http", path="/api/data", timeout=5):
    if isinstance(port, bool) or not str(port).isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError("El puerto debe estar entre 1 y 65535.")
    if scheme not in ("http", "https"):
        raise ValueError("El protocolo debe ser HTTP o HTTPS.")
    if path not in ("/", "/api/data"):
        raise ValueError("Solo se pueden comprobar la página raíz o la API local.")

    port = int(port)
    if scheme == "https":
        connection = http.client.HTTPSConnection(
            "127.0.0.1", port, timeout=timeout, context=ssl.create_default_context(),
        )
    else:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        connection.request(
            "GET", path,
            headers={"Accept": "*/*", "Connection": "close", "Range": "bytes=0-0"},
        )
        response = connection.getresponse()
        header_pairs = response.getheaders()
    finally:
        connection.close()

    headers = {}
    cookies = []
    for name, value in header_pairs:
        normalized = name.lower()
        if normalized == "set-cookie":
            cookies.append(value.lower())
        else:
            headers[normalized] = value.strip()

    checks = []

    def add_check(name, status, detail):
        checks.append({"name": name, "status": status, "detail": detail})

    csp = headers.get("content-security-policy", "")
    if not csp:
        add_check("Content-Security-Policy", "fail", "No se encontró la cabecera CSP.")
    elif "unsafe-inline" in csp.lower() or "unsafe-eval" in csp.lower():
        add_check("Content-Security-Policy", "warn", "Existe CSP, pero permite contenido inline o eval.")
    else:
        add_check("Content-Security-Policy", "pass", "CSP presente sin unsafe-inline ni unsafe-eval.")

    content_type = headers.get("x-content-type-options", "").lower()
    add_check(
        "X-Content-Type-Options",
        "pass" if content_type == "nosniff" else "fail",
        "Configurado como nosniff." if content_type == "nosniff" else "Falta nosniff.",
    )

    frame_policy = headers.get("x-frame-options", "").lower()
    if frame_policy in ("deny", "sameorigin") or "frame-ancestors" in csp.lower():
        add_check("Protección contra framing", "pass", "X-Frame-Options o CSP frame-ancestors presente.")
    else:
        add_check("Protección contra framing", "fail", "Falta X-Frame-Options o CSP frame-ancestors.")

    for name, header in (
        ("Referrer-Policy", "referrer-policy"),
        ("Permissions-Policy", "permissions-policy"),
    ):
        value = headers.get(header)
        add_check(
            name, "pass" if value else "fail",
            f"Configurado: {value[:180]}." if value else f"Falta la cabecera {name}.",
        )

    if scheme == "https":
        hsts = headers.get("strict-transport-security", "")
        hsts_match = re.search(r"(?:^|;)\s*max-age=(\d+)", hsts, re.IGNORECASE)
        hsts_age = int(hsts_match.group(1)) if hsts_match else None
        if hsts_age is None:
            add_check("HSTS", "fail", "Falta Strict-Transport-Security con max-age válido.")
        elif hsts_age < 15552000:
            add_check("HSTS", "warn", f"max-age es {hsts_age}; se recomienda al menos 15552000.")
        else:
            add_check("HSTS", "pass", f"max-age configurado: {hsts_age} segundos.")
    else:
        add_check("HSTS", "na", "No aplica a una conexión HTTP sin TLS.")

    if cookies:
        missing = [
            flag for flag in ("httponly", "secure", "samesite=")
            if any(flag not in cookie for cookie in cookies)
        ]
        add_check(
            "Atributos de cookies", "warn" if missing else "pass",
            "Revisar HttpOnly, Secure y SameSite." if missing else "Las cookies incluyen atributos recomendados.",
        )
    else:
        add_check("Atributos de cookies", "na", "La respuesta no establece cookies.")

    disclosure = [
        f"{name}: {headers[name.lower()]}"
        for name in ("Server", "X-Powered-By") if headers.get(name.lower())
    ]
    add_check(
        "Divulgación de tecnología", "warn" if disclosure else "pass",
        ("Cabeceras visibles: " + "; ".join(disclosure)) if disclosure else "No se detectaron cabeceras de versión.",
    )

    rate_headers = {
        key: headers[key]
        for key in (
            "ratelimit-limit", "ratelimit-remaining", "ratelimit-reset",
            "x-ratelimit-limit", "x-ratelimit-remaining", "retry-after",
        )
        if key in headers
    }
    limit_value = rate_headers.get("ratelimit-limit") or rate_headers.get("x-ratelimit-limit")
    add_check(
        "Rate limiting",
        "pass" if limit_value else "warn",
        (
            "Cabeceras de límite detectadas: "
            + ", ".join(f"{key}: {value}" for key, value in rate_headers.items())
            if limit_value else
            "No se detectaron cabeceras; no se envió tráfico repetido para inferir límites."
        ),
    )
    add_check(
        "Transporte TLS", "pass" if scheme == "https" else "warn",
        "Certificado TLS validado por el cliente." if scheme == "https" else "La conexión usa HTTP sin cifrar.",
    )
    return {
        "target": f"{scheme}://127.0.0.1:{port}{path}",
        "http_status": response.status,
        "checks": checks,
    }

NETWORK_WEB = r"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SMR · Centro de red</title><style>
:root{color-scheme:dark;--bg:#08111a;--side:#0b1722;--panel:#101d29;--panel2:#142635;
--line:#20384a;--text:#e9f7ff;--muted:#91a9b8;--accent:#43d9ff;--blue:#79b9ff;--warn:#ffc66d}
*{box-sizing:border-box}html,body{max-width:100%;overflow-x:hidden}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 "Segoe UI",Arial,sans-serif}
.shell{min-height:100vh;display:grid;grid-template-columns:220px minmax(0,1fr)}
.sidebar{position:sticky;top:0;height:100vh;padding:22px 15px;background:var(--side);border-right:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:10px;margin:2px 6px 30px;font-weight:700;letter-spacing:.04em}
.brand-mark{display:grid;place-items:center;width:34px;height:34px;border-radius:10px;background:#103d53;color:#c8f2ff;
box-shadow:0 0 18px #25c9ff36}
.nav-label{margin:18px 9px 7px;color:#77827d;font-size:10px;font-weight:700;letter-spacing:.12em}
.nav a{display:block;padding:9px 10px;margin:3px 0;border-radius:7px;color:#c7cfca;text-decoration:none}
.nav a:hover,.nav a.active{background:#142c3c;color:#bceeff}.local{position:absolute;bottom:20px;left:20px;
right:20px;color:var(--muted);font-size:11px}.local strong{display:block;margin-bottom:4px;color:var(--accent)}
.main{min-width:0}.topbar{display:flex;align-items:center;justify-content:space-between;gap:16px;
padding:22px 30px;border-bottom:1px solid var(--line);background:#0b1722}
h1{margin:0;font-size:21px;font-weight:650} .subtitle{margin:4px 0 0;color:var(--muted);font-size:12px}
.top-actions{display:flex;align-items:center;gap:12px}.stamp{color:var(--muted);font-size:11px}
button{border:1px solid #267596;border-radius:8px;background:#123d53;color:#e5faff;padding:9px 13px;
font:inherit;cursor:pointer;transition:background .15s,border-color .15s}button:hover{background:#185675}
.content{max-width:1500px;margin:auto;padding:24px 30px 34px}
section[id]{scroll-margin-top:20px}
.eyebrow{margin-bottom:10px;color:#91a19a;font-size:10px;font-weight:700;letter-spacing:.13em}
.metrics{display:grid;grid-template-columns:repeat(5,minmax(130px,1fr));gap:12px;margin-bottom:16px}
.metric-card,.panel{min-width:0;border:1px solid var(--line);border-radius:11px;background:var(--panel)}
.metric-card{padding:14px 15px}.muted{color:var(--muted);font-size:11px}
.metric{margin-top:5px;font-size:21px;font-weight:650;color:#b8efff;overflow-wrap:anywhere}
.panel{padding:16px;margin-bottom:14px}.panel-heading{display:flex;align-items:center;justify-content:space-between;
gap:12px;margin-bottom:12px}.panel h2{margin:0;font-size:14px;font-weight:620}.subtle{font-size:11px;color:var(--muted)}
.columns{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,.85fr);gap:14px}
.columns>*{min-width:0}
.table-wrap{width:100%;min-width:0;max-width:100%;overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:12px}
th{color:#aab5af;font-size:10px;font-weight:650;letter-spacing:.04em}
td,th{text-align:left;padding:10px 9px;border-bottom:1px solid #2c3337;white-space:nowrap}
tbody tr:hover{background:#202629}.status-pill{display:inline-block;padding:3px 7px;border-radius:20px;
background:#263b32;color:#b9e8d0;font-size:10px}.status-pill.off{background:#343536;color:#aab0ad}
pre{white-space:pre-wrap;overflow-wrap:anywhere;overflow:auto;max-height:310px;margin:0;padding:12px;border:1px solid var(--line);
border-radius:8px;background:#111517;color:#c6d0ca;font:12px/1.55 Consolas,monospace}
.search{width:min(230px,45vw);border:1px solid var(--line);border-radius:7px;background:#111517;
padding:8px;color:var(--text);outline:0}.search:focus{border-color:var(--accent)}
.security-controls{display:flex;align-items:end;gap:10px;flex-wrap:wrap}
.security-controls label{display:grid;gap:5px;color:var(--muted);font-size:10px}
.security-controls input,.security-controls select{min-width:130px;border:1px solid var(--line);
border-radius:7px;background:#0a1722;padding:8px;color:var(--text);font:inherit}
.security-controls input[type=number]{width:120px;min-width:120px}
.security-note{margin:10px 0;color:var(--muted);font-size:11px}
.audit-status{min-height:20px;margin:9px 0;color:var(--blue);font-size:11px}
.check-pill{display:inline-block;min-width:66px;padding:3px 7px;border-radius:20px;text-align:center;
font-size:10px;font-weight:650;text-transform:uppercase}
.check-pill.pass{background:#123d38;color:#7af0d2}.check-pill.warn{background:#46341b;color:#ffd18a}
.check-pill.fail{background:#4b2228;color:#ffacb4}.check-pill.na{background:#26333e;color:#b5c5ce}
.audit-table td:nth-child(2){white-space:normal}.audit-table td:last-child{white-space:normal;min-width:250px}
.footer{padding:5px 0 15px;text-align:center;color:#76817b;font-size:10px}
@media(max-width:1100px){.metrics{grid-template-columns:repeat(3,minmax(125px,1fr))}}
@media(max-width:760px){.shell{grid-template-columns:1fr}.sidebar{position:static;height:auto;padding:10px 15px;
border-right:0;border-bottom:1px solid var(--line)}.brand{margin:2px 4px 8px}.nav{display:flex;overflow:auto;gap:4px}
.nav-label,.local{display:none}.nav a{white-space:nowrap}.topbar{padding:18px}.content{padding:16px}
.columns{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:430px){.metrics{grid-template-columns:1fr 1fr}.topbar{align-items:flex-start;flex-direction:column}
.top-actions{width:100%;justify-content:space-between}}
</style></head><body><div class="shell">
<aside class="sidebar"><div class="brand"><div class="brand-mark">N</div><span>SMR · NETWORK</span></div>
<div class="nav-label">AUDITORÍA LOCAL</div><nav class="nav">
<a class="active" href="#overview">Resumen</a><a href="#interfaces">Adaptadores</a>
<a href="#connections">Conexiones</a><a href="#wireless">Wi-Fi</a><a href="#tables">Rutas y ARP</a>
<a href="#security">OWASP / límites</a></nav>
<div class="local"><strong>● Solo este equipo</strong>Datos consultados localmente. Panel enlazado a 127.0.0.1.</div></aside>
<div class="main"><header class="topbar"><div><h1>Centro de red</h1>
<p class="subtitle">Inventario, conectividad y tráfico · vista local de auditoría</p></div>
<div class="top-actions"><span id="stamp" class="stamp">Esperando datos…</span>
<button id="refreshButton" type="button">Actualizar</button></div></header>
<main class="content"><section id="overview"><div class="eyebrow">ESTADO DE LA RED</div>
<div class="metrics" id="metrics"></div></section>
<section class="panel" id="interfaces"><div class="panel-heading"><h2>Adaptadores de red</h2>
<span class="subtle">Direcciones y estado de enlace</span></div><div class="table-wrap">
<table><thead><tr><th>Interfaz</th><th>Estado</th><th>IPv4</th><th>MAC</th><th>Velocidad</th></tr></thead>
<tbody id="adapters"></tbody></table></div></section>
<div class="columns"><section class="panel" id="connections"><div class="panel-heading">
<div><h2>Conexiones activas</h2><span class="subtle">Sockets observados en el equipo</span></div>
<input id="connectionSearch" class="search" placeholder="Filtrar conexiones..." aria-label="Filtrar conexiones"></div>
<div class="table-wrap"><table><thead><tr><th>Proceso</th><th>Estado</th>
<th>Local</th><th>Remoto</th></tr></thead><tbody id="connectionRows"></tbody></table></div></section>
<section class="panel" id="wireless"><div class="panel-heading"><h2>Redes Wi-Fi cercanas</h2>
<span class="subtle">Información visible para Windows</span></div><pre id="wifi"></pre></section></div>
<section class="panel" id="tables"><div class="panel-heading"><h2>Vecinos y encaminamiento</h2>
<span class="subtle">Tablas locales del sistema</span></div><div class="columns">
<div><div class="muted">ARP</div><pre id="arp"></pre></div>
<div><div class="muted">Rutas</div><pre id="routes"></pre></div></div></section>
<section class="panel" id="security"><div class="panel-heading"><h2>Auditoría OWASP y rate limiting</h2>
<span class="subtle">Comprobación pasiva de un servicio en este equipo</span></div>
<div class="security-controls">
<label for="securityScheme">PROTOCOLO<select id="securityScheme"><option value="http">HTTP</option>
<option value="https">HTTPS</option></select></label>
<label for="securityPort">PUERTO LOCAL<input id="securityPort" type="number" min="1" max="65535" value="8766"></label>
<label for="securityPath">RUTA<select id="securityPath"><option value="/api/data">API /api/data</option>
<option value="/">Página raíz</option></select></label>
<button id="auditButton" type="button">Auditar localhost</button></div>
<div class="security-note">Solo envía una petición GET a 127.0.0.1 y lee las cabeceras; no escanea puertos,
no envía payloads ni genera tráfico de carga. El panel limita /api/data a 30 y /api/owasp a 6 peticiones por minuto.</div>
<div id="auditStatus" class="audit-status" role="status" aria-live="polite">Elige un puerto local para empezar.</div>
<div class="table-wrap"><table class="audit-table"><thead><tr><th>Comprobación</th><th>Estado</th><th>Resultado</th>
</tr></thead><tbody id="auditRows"></tbody></table></div></section>
<div class="footer">SMR WinUtil · los resultados no salen de este ordenador</div></main></div></div>
<script>
const cell=(row,value)=>{const td=document.createElement('td');td.textContent=value??'';row.append(td)};
const navLinks=Array.from(document.querySelectorAll('.nav a'));
function activateNav(hash){const selected=navLinks.find(link=>link.hash===hash)||navLinks[0];
navLinks.forEach(link=>link.classList.toggle('active',link===selected))}
navLinks.forEach(link=>link.addEventListener('click',event=>{const target=document.getElementById(link.hash.slice(1));
if(!target)return;event.preventDefault();target.scrollIntoView({behavior:'smooth',block:'start'});
history.replaceState(null,'',link.hash);activateNav(link.hash)}));
window.addEventListener('hashchange',()=>activateNav(window.location.hash));
if(window.location.hash)activateNav(window.location.hash);
let connectionData=[],refreshController=null,refreshId=0,auditController=null,auditId=0;
function renderConnections(items){const body=document.querySelector('#connectionRows');body.replaceChildren();
items.forEach(x=>{const row=document.createElement('tr');[x.proceso,x.estado,x.local,x.remoto].forEach(v=>cell(row,v));body.append(row)})}
async function refresh(){if(refreshController)return;
const requestId=++refreshId,controller=new AbortController();refreshController=controller;
document.querySelector('#refreshButton').disabled=true;document.querySelector('#stamp').textContent='Actualizando…';
try{const r=await fetch('/api/data',{signal:controller.signal});const d=await r.json();
if(requestId!==refreshId)return;if(!r.ok)throw Error(d.error||'HTTP '+r.status);
document.querySelector('#stamp').textContent='Actualizado: '+d.fecha;
document.querySelector('#metrics').replaceChildren();
[['Equipo',d.equipo],['Adaptadores activos',d.resumen.adaptadores],
['Puerta de enlace',d.gateway||'N/D'],['Conexiones',d.resumen.conexiones],
['Redes Wi-Fi',d.resumen.wifi]].forEach(([k,v])=>{
const card=document.createElement('div'),label=document.createElement('div'),value=document.createElement('div');
card.className='metric-card';label.className='muted';label.textContent=k;value.className='metric';value.textContent=v;
card.append(label,value);document.querySelector('#metrics').append(card)});
const a=document.querySelector('#adapters');a.replaceChildren();d.adaptadores.forEach(x=>{
const row=document.createElement('tr'),status=document.createElement('span');
status.className='status-pill'+(x.activo?'':' off');status.textContent=x.activo?'Activa':'Inactiva';
[x.nombre,status,x.ipv4.join(', '),x.mac,x.velocidad].forEach(v=>{
if(v===status){const td=document.createElement('td');td.append(status);row.append(td)}else cell(row,v)});
a.append(row)});
connectionData=d.conexiones;filterConnections();
document.querySelector('#wifi').textContent=d.wifi||'No se encontraron redes o no hay adaptador Wi-Fi.';
document.querySelector('#arp').textContent=d.arp;document.querySelector('#routes').textContent=d.rutas;
}catch(e){if(e.name!=='AbortError'&&requestId===refreshId)document.querySelector('#stamp').textContent='Error: '+e.message}
finally{if(requestId===refreshId){refreshController=null;document.querySelector('#refreshButton').disabled=false}}}
function filterConnections(){const term=document.querySelector('#connectionSearch').value.toLowerCase();
renderConnections(connectionData.filter(x=>[x.proceso,x.estado,x.local,x.remoto].join(' ').toLowerCase().includes(term)))}
document.querySelector('#connectionSearch').addEventListener('input',filterConnections);
async function auditSecurity(){if(auditController)auditController.abort();
const requestId=++auditId,controller=new AbortController();auditController=controller;
const button=document.querySelector('#auditButton');button.disabled=true;
document.querySelector('#auditStatus').textContent='Revisando cabeceras locales…';
try{const params=new URLSearchParams({port:document.querySelector('#securityPort').value,
scheme:document.querySelector('#securityScheme').value,path:document.querySelector('#securityPath').value});
const r=await fetch('/api/owasp?'+params.toString(),{signal:controller.signal}),data=await r.json();
if(requestId!==auditId)return;if(!r.ok)throw Error(data.error||'HTTP '+r.status);
const rows=document.querySelector('#auditRows');rows.replaceChildren();
data.checks.forEach(check=>{const row=document.createElement('tr'),status=document.createElement('span');
status.className='check-pill '+check.status;status.textContent=check.status==='na'?'N/A':check.status;
cell(row,check.name);const statusCell=document.createElement('td');statusCell.append(status);row.append(statusCell);
cell(row,check.detail);rows.append(row)});
document.querySelector('#auditStatus').textContent='Resultado para '+data.target+' · HTTP '+data.http_status;
}catch(e){if(e.name!=='AbortError'&&requestId===auditId)document.querySelector('#auditStatus').textContent='Error: '+e.message}
finally{if(requestId===auditId){auditController=null;button.disabled=false}}}
document.querySelector('#refreshButton').addEventListener('click',refresh);
document.querySelector('#auditButton').addEventListener('click',auditSecurity);
window.addEventListener('pagehide',()=>{if(refreshController)refreshController.abort();if(auditController)auditController.abort()});
refresh();setInterval(refresh,15000);
</script></body></html>"""


class NetworkDashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, _format, *_args):
        return

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path == "/":
            self._send_body(200, "text/html; charset=utf-8", NETWORK_WEB.encode("utf-8"))
            return
        if parsed.path not in RATE_LIMITS:
            self._send_json(404, {"error": "Ruta no encontrada."})
            return

        limit = RATE_LIMITS[parsed.path]
        rate = _NETWORK_RATE_LIMITER.check(
            (self.client_address[0], parsed.path), limit,
        )
        if not rate["allowed"]:
            self._send_json(429, {
                "error": "Límite de peticiones alcanzado.",
                "retry_after": rate["reset"],
            }, rate)
            return

        if parsed.path == "/api/data":
            self._send_json(200, network_dashboard_data(), rate)
            return

        query = parse_qs(parsed.query)
        try:
            result = audit_local_web_service(
                query.get("port", ["8766"])[0],
                query.get("scheme", ["http"])[0],
                query.get("path", ["/api/data"])[0],
            )
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)}, rate)
            return
        except (OSError, http.client.HTTPException) as exc:
            self._send_json(502, {"error": f"No se pudo comprobar el servicio local: {exc}"}, rate)
            return
        self._send_json(200, result, rate)

    def _send_json(self, status, data, rate=None):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_body(status, "application/json; charset=utf-8", body, rate)

    def _send_body(self, status, content_type, body, rate=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", _network_dashboard_csp())
        if rate:
            self.send_header("RateLimit-Limit", str(rate["limit"]))
            self.send_header("RateLimit-Remaining", str(rate["remaining"]))
            self.send_header("RateLimit-Reset", str(rate["reset"]))
            self.send_header("X-RateLimit-Limit", str(rate["limit"]))
            self.send_header("X-RateLimit-Remaining", str(rate["remaining"]))
            if status == 429:
                self.send_header("Retry-After", str(rate["reset"]))
        self.end_headers()
        self.wfile.write(body)


def _network_dashboard_csp():
    style = NETWORK_WEB.split("<style>", 1)[1].split("</style>", 1)[0]
    script = NETWORK_WEB.split("<script>", 1)[1].split("</script>", 1)[0]
    style_hash = base64.b64encode(hashlib.sha256(style.encode("utf-8")).digest()).decode("ascii")
    script_hash = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
    return (
        "default-src 'self'; "
        f"style-src 'sha256-{style_hash}'; "
        f"script-src 'sha256-{script_hash}'; "
        "connect-src 'self'; img-src 'self' data:; font-src 'self'; "
        "base-uri 'none'; form-action 'self'; object-src 'none'; frame-ancestors 'none'"
    )


def network_dashboard_data():
    interfaces = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    adapters = []
    for name, addresses in interfaces.items():
        status = stats.get(name)
        adapters.append({
            "nombre": name,
            "activo": bool(status and status.isup),
            "ipv4": [item.address for item in addresses if item.family == socket.AF_INET],
            "mac": next((item.address for item in addresses if item.family == psutil.AF_LINK), ""),
            "velocidad": f"{status.speed} Mbps" if status and status.speed else "N/D",
        })

    connections = []
    try:
        for item in psutil.net_connections(kind="inet"):
            if not item.laddr and not item.raddr:
                continue
            try:
                process = psutil.Process(item.pid).name() if item.pid else "Sistema"
            except psutil.Error:
                process = "Desconocido"
            connections.append({
                "proceso": process,
                "estado": item.status,
                "local": f"{item.laddr.ip}:{item.laddr.port}" if item.laddr else "-",
                "remoto": f"{item.raddr.ip}:{item.raddr.port}" if item.raddr else "-",
            })
    except psutil.Error:
        connections = []

    def command_output(args):
        try:
            result = subprocess.run(
                args, capture_output=True, text=True, errors="replace", timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return (result.stdout or result.stderr).strip()
        except (OSError, subprocess.TimeoutExpired) as exc:
            return str(exc)

    wifi = command_output(["netsh", "wlan", "show", "networks", "mode=bssid"])
    gateway = command_output([
        "powershell", "-NoProfile", "-Command",
        "(Get-NetRoute -AddressFamily IPv4 -PolicyStore ActiveStore | "
        "Where-Object {$_.DestinationPrefix -eq '0.0.0.0/0'} | "
        "Select-Object -First 1 -ExpandProperty NextHop)",
    ])
    return {
        "fecha": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"),
        "equipo": socket.gethostname(),
        "gateway": gateway,
        "adaptadores": adapters,
        "conexiones": connections[:300],
        "wifi": wifi,
        "arp": command_output(["arp", "-a"]),
        "rutas": command_output(["route", "print"]),
        "resumen": {
            "adaptadores": sum(adapter["activo"] for adapter in adapters),
            "conexiones": len(connections),
            "wifi": sum(line.strip().lower().startswith("ssid ") for line in wifi.splitlines()),
        },
    }


class NetworkTab(BaseTab):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._busy = False
        self._scan_cancel = threading.Event()
        self._last_results = {}
        self._pktmon_proc = None
        self._web_server = None
        self._web_thread = None
        self._inventory_loaded = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = self.make_header(
            "Red y Auditoría OSINT",
            "Análisis defensivo de redes locales, Wi-Fi y tráfico. No incluye explotación ni ruptura de cifrado.",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        notebook = ctk.CTkTabview(self, fg_color=COLORS["bg_card"])
        notebook.grid(row=1, column=0, sticky="nsew")

        inventory = notebook.add("Inventario")
        wifi = notebook.add("Wi-Fi / Wardriving")
        scanner = notebook.add("Escáner")
        traffic = notebook.add("Tráfico")

        self._build_inventory(inventory)
        self._build_wifi(wifi)
        self._build_scanner(scanner)
        self._build_traffic(traffic)

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew", pady=(10, 0))

        ctk.CTkButton(
            actions, text="Ejecutar auditoría completa",
            command=self._run_full_audit, height=36,
        ).pack(side="left")
        ctk.CTkButton(
            actions, text="Exportar informe", width=150, height=36,
            fg_color=COLORS["bg_card_hover"], command=self._export_report,
        ).pack(side="left", padx=8)
        ctk.CTkButton(
            actions, text="Abrir panel web", width=150, height=36,
            fg_color=COLORS["bg_card_hover"], command=self._open_web_dashboard,
        ).pack(side="left")
        self._btn_cancel = ctk.CTkButton(
            actions, text="Cancelar", width=100, height=36,
            fg_color=COLORS["danger"], state="disabled",
            command=self._cancel,
        )
        self._btn_cancel.pack(side="right")

    def on_show(self):
        if self._inventory_loaded:
            return
        self._inventory_loaded = True
        self.app.tasks.run_bg(
            self._initial_inventory,
            on_done=self._show_initial_inventory,
            on_error=self._on_worker_error,
            name="network-initial-inventory",
        )

    def _initial_inventory(self):
        return {
            "adaptadores": self._get_adapters_report(),
            "gateway": self._get_gateway(),
            "arp": self._run_command(["arp", "-a"]),
            "wifi": self._run_command(["netsh", "wlan", "show", "networks", "mode=bssid"]),
        }

    def _show_initial_inventory(self, report):
        adapters = report["adaptadores"]
        active = [item for item in adapters if item["activo"]]
        lines = [
            f"Puerta de enlace: {report['gateway'] or 'No detectada'}",
            f"Adaptadores activos: {len(active)} de {len(adapters)}",
            "",
        ]
        lines.extend(
            f"{item['nombre']} · {'activo' if item['activo'] else 'inactivo'} · "
            + ", ".join(address["direccion"] for address in item["direcciones"])
            for item in adapters
        )
        self._set_output(self._adapter_text, "\n".join(lines))
        self._set_output(self._local_text, "Tabla ARP\n" + report["arp"])
        self._set_wifi(report["wifi"])
        self._last_results.update(report)

    def _build_inventory(self, parent):
        parent.grid_columnconfigure((0, 1), weight=1)
        parent.grid_rowconfigure(1, weight=1)

        cards = ctk.CTkFrame(parent, fg_color="transparent")
        cards.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(4, 8))

        ctk.CTkButton(cards, text="Actualizar adaptadores", command=self._show_adapters).pack(side="left", padx=(0, 6))
        ctk.CTkButton(cards, text="Tabla ARP", command=self._show_arp).pack(side="left", padx=6)
        ctk.CTkButton(cards, text="Rutas", command=self._show_routes).pack(side="left", padx=6)
        ctk.CTkButton(cards, text="Puertos locales", command=self._show_ports).pack(side="left", padx=6)
        ctk.CTkButton(cards, text="Abrir gateway", command=self._open_gateway).pack(side="left", padx=6)

        self._adapter_text = self._make_output(parent, "Adaptadores activos")
        self._adapter_text.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=8)
        self._local_text = self._make_output(parent, "Vecinos y servicios")
        self._local_text.grid(row=1, column=1, sticky="nsew", padx=(4, 8), pady=8)

    def _make_output(self, parent, title):
        frame = ctk.CTkFrame(parent, fg_color=COLORS["bg_main"])
        ctk.CTkLabel(
            frame, text=title, anchor="w",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=COLORS["accent"],
        ).pack(fill="x", padx=10, pady=(8, 4))
        textbox = ctk.CTkTextbox(frame, wrap="none", fg_color=COLORS["bg_console"])
        textbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        textbox.configure(state="disabled")
        return frame

    def _set_output(self, frame, text):
        textbox = frame.winfo_children()[-1]
        textbox.configure(state="normal")
        textbox.delete("1.0", "end")
        textbox.insert("1.0", text)
        textbox.configure(state="disabled")

    def _show_adapters(self):
        lines = []
        gateway = ""
        try:
            for name, addrs in psutil.net_if_addrs().items():
                stats = psutil.net_if_stats().get(name)
                ipv4 = [a.address for a in addrs if a.family == socket.AF_INET]
                mac = next((a.address for a in addrs if a.family == psutil.AF_LINK), "")
                line = f"[{name}]"
                if stats:
                    line += f" {'activo' if stats.isup else 'inactivo'} · {stats.speed or 0} Mbps"
                if ipv4:
                    line += f"\n  IPv4: {', '.join(ipv4)}"
                if mac:
                    line += f"\n  MAC: {mac}"
                lines.append(line)

        except Exception as exc:
            lines.append(f"Error: {exc}")

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Get-NetRoute -AddressFamily IPv4 -PolicyStore ActiveStore | "
                 "Where-Object {$_.DestinationPrefix -eq '0.0.0.0/0'} | "
                 "Select-Object InterfaceAlias,NextHop,RouteMetric | Format-Table -HideTableHeaders"],
                capture_output=True, text=True, timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            gateway = result.stdout.strip()
        except Exception:
            pass

        text = "\n\n".join(lines) or "No se encontraron adaptadores."
        if gateway:
            text += "\n\nPuertas de enlace:\n" + gateway
        self._set_output(self._adapter_text, text)
        self._last_results["adaptadores"] = text

    def _show_arp(self):
        output = self._run_command(["arp", "-a"])
        self._set_output(self._local_text, output)
        self._last_results["arp"] = output

    def _show_routes(self):
        output = self._run_command(["route", "print"])
        self._set_output(self._local_text, output)
        self._last_results["rutas"] = output

    def _show_ports(self):
        output = self._run_command(["netstat", "-ano"])
        self._set_output(self._local_text, output)
        self._last_results["puertos_locales"] = output

    def _open_gateway(self):
        gateway = self._get_gateway()
        if not gateway:
            messagebox.showwarning(APP_NAME, "No se encontró una puerta de enlace activa.", parent=self)
            return
        os.startfile(f"http://{gateway}")  # type: ignore[attr-defined]

    def _build_wifi(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)
        tools = ctk.CTkFrame(parent, fg_color="transparent")
        tools.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        ctk.CTkButton(tools, text="Escanear redes cercanas", command=self._scan_wifi).pack(side="left")
        ctk.CTkButton(
            tools, text="Perfiles Wi-Fi conocidos",
            fg_color=COLORS["bg_card_hover"], command=self._show_wifi_profiles,
        ).pack(side="left", padx=8)
        ctk.CTkButton(
            tools, text="Exportar JSON",
            fg_color=COLORS["bg_card_hover"], command=self._export_wifi,
        ).pack(side="left")

        self._wifi_output = ctk.CTkTextbox(parent, fg_color=COLORS["bg_console"], wrap="none")
        self._wifi_output.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self._wifi_output.configure(state="disabled")

    def _set_wifi(self, text):
        self._wifi_output.configure(state="normal")
        self._wifi_output.delete("1.0", "end")
        self._wifi_output.insert("1.0", text)
        self._wifi_output.configure(state="disabled")

    def _scan_wifi(self):
        if self._busy:
            return
        self.app.tasks.run_bg(
            lambda: self._run_command(["netsh", "wlan", "show", "networks", "mode=bssid"]),
            on_done=self._on_wifi_done,
            on_error=self._on_worker_error,
            name="wifi-scan",
        )

    def _on_wifi_done(self, output):
        self._set_wifi(output)
        self._last_results["wifi"] = output

    def _show_wifi_profiles(self):
        output = self._run_command(["netsh", "wlan", "show", "profiles"])
        self._set_wifi(output)
        self._last_results["wifi_profiles"] = output

    def _export_wifi(self):
        report = {
            "capturado": datetime.now().isoformat(),
            "wifi": self._last_results.get("wifi", ""),
            "perfiles": self._last_results.get("wifi_profiles", ""),
        }
        self._save_json(report, "SMR_Wifi")

    def _build_scanner(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        controls = ctk.CTkFrame(parent, fg_color="transparent")
        controls.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        ctk.CTkLabel(controls, text="Red/CIDR:", text_color=COLORS["text"]).pack(side="left")
        self._cidr = ctk.CTkEntry(controls, width=180)
        self._cidr.pack(side="left", padx=8)
        self._cidr.insert(0, self._guess_local_cidr())
        ctk.CTkLabel(controls, text="Timeout ms:", text_color=COLORS["text"]).pack(side="left")
        self._timeout = ctk.CTkEntry(controls, width=70)
        self._timeout.pack(side="left", padx=8)
        self._timeout.insert(0, "350")
        ctk.CTkButton(controls, text="Escaneo seguro", command=self._start_scan).pack(side="left", padx=8)

        ctk.CTkLabel(
            parent, text="Se permiten redes privadas; una tanda puede abarcar hasta 65.534 hosts con puertos estándar.",
            text_color=COLORS["text_dim"],
        ).grid(row=1, column=0, sticky="w", padx=8)

        self._scan_output = ctk.CTkTextbox(parent, fg_color=COLORS["bg_console"], wrap="none")
        self._scan_output.grid(row=2, column=0, sticky="nsew", padx=8, pady=(4, 8))
        self._scan_output.configure(state="disabled")

    def _guess_local_cidr(self):
        gateway = self._get_gateway()
        if not gateway:
            return "192.168.1.0/24"
        address = gateway.rsplit(".", 1)[0] + ".0"
        return address + "/24"

    def _set_scan(self, text):
        self._scan_output.configure(state="normal")
        self._scan_output.delete("1.0", "end")
        self._scan_output.insert("1.0", text)
        self._scan_output.configure(state="disabled")

    def _start_scan(self):
        if self._busy:
            return
        try:
            network = ipaddress.ip_network(self._cidr.get().strip(), strict=False)
            timeout = max(50, min(2000, int(self._timeout.get())))
            if network.prefixlen < 8:
                messagebox.showwarning(
                    APP_NAME,
                    "Por seguridad el escaneo se limita a redes privadas /8 o más pequeñas.",
                    parent=self,
                )
                return
            if not network.is_private:
                messagebox.showwarning(
                    APP_NAME,
                    "Solo se permiten redes privadas para evitar escaneo externo.",
                    parent=self,
                )
                return
        except (ValueError, TypeError) as exc:
            messagebox.showerror(APP_NAME, f"CIDR no válido:\n{exc}", parent=self)
            return

        self._scan_cancel.clear()
        self._set_busy(True)
        self._set_scan("Preparando escaneo...\n")
        self.app.tasks.run_bg(
            lambda: self._scan_worker(str(network), timeout),
            on_done=self._on_scan_done,
            on_error=self._on_worker_error,
            name="network-scanner",
        )

    def _scan_worker(self, cidr, timeout_ms):
        network = ipaddress.ip_network(cidr)
        addresses = list(network.hosts())
        if len(addresses) > 65534:
            addresses = addresses[:65534]
        found = []

        def probe(address):
            if self._scan_cancel.is_set():
                return None
            ip = str(address)
            result = subprocess.run(
                ["ping", "-n", "1", "-w", str(timeout_ms), ip],
                capture_output=True, text=True, timeout=(timeout_ms / 1000) + 2,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode != 0:
                return None

            try:
                host = socket.gethostbyaddr(ip)[0]
            except (socket.herror, socket.gaierror, OSError):
                host = ""

            open_ports = []
            for port in COMMON_PORTS:
                if self._scan_cancel.is_set():
                    break
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.settimeout(timeout_ms / 1000)
                    if sock.connect_ex((ip, port)) == 0:
                        open_ports.append(port)
            return {"ip": ip, "hostname": host, "ports": open_ports}

        with ThreadPoolExecutor(max_workers=64) as pool:
            futures = [pool.submit(probe, address) for address in addresses]
            for future in as_completed(futures):
                item = future.result()
                if item:
                    found.append(item)
        found.sort(key=lambda item: ipaddress.ip_address(item["ip"]))
        return found

    def _on_scan_done(self, found):
        lines = [
            f"Hosts activos: {len(found)}",
            f"Hora: {datetime.now():%Y-%m-%d %H:%M:%S}",
            "",
        ]
        for item in found:
            ports = ", ".join(map(str, item["ports"])) or "-"
            hostname = item["hostname"] or "-"
            lines.append(f"{item['ip']}  {hostname}  puertos: {ports}")
        text = "\n".join(lines)
        self._set_scan(text)
        self._last_results["escaneo"] = text
        self._set_busy(False)

    def _build_traffic(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        tools = ctk.CTkFrame(parent, fg_color="transparent")
        tools.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        ctk.CTkButton(tools, text="Conexiones actuales", command=self._show_connections).pack(side="left")
        ctk.CTkButton(
            tools, text="Estadísticas por proceso",
            fg_color=COLORS["bg_card_hover"], command=self._show_process_connections,
        ).pack(side="left", padx=8)
        ctk.CTkButton(
            tools, text="Iniciar pktmon 30 s",
            fg_color=COLORS["bg_card_hover"], command=self._start_pktmon,
        ).pack(side="left")

        ctk.CTkLabel(
            parent,
            text="pktmon es la captura incluida en Windows. Para análisis profundo se puede abrir el PCAP "
                 "con Wireshark/TShark si están instalados.",
            text_color=COLORS["text_dim"], justify="left",
        ).grid(row=1, column=0, sticky="w", padx=8)

        self._traffic_output = ctk.CTkTextbox(parent, fg_color=COLORS["bg_console"], wrap="none")
        self._traffic_output.grid(row=2, column=0, sticky="nsew", padx=8, pady=(4, 8))
        self._traffic_output.configure(state="disabled")

    def _set_traffic(self, text):
        self._traffic_output.configure(state="normal")
        self._traffic_output.delete("1.0", "end")
        self._traffic_output.insert("1.0", text)
        self._traffic_output.configure(state="disabled")

    def _show_connections(self):
        lines = []
        counts = {}
        try:
            for conn in psutil.net_connections(kind="inet"):
                local = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "-"
                remote = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "-"
                key = (conn.status, conn.type)
                counts[key] = counts.get(key, 0) + 1
                pid = conn.pid or "-"
                lines.append(f"{conn.status:<11} pid={pid:<6} {local:<25} -> {remote}")
        except (psutil.AccessDenied, psutil.Error) as exc:
            lines.append(f"No se pudieron enumerar todas las conexiones: {exc}")

        summary = "RESUMEN\n" + "\n".join(f"{status}/{kind}: {count}" for (status, kind), count in counts.items())
        output = summary + "\n\nCONEXIONES\n" + "\n".join(lines)
        self._set_traffic(output)
        self._last_results["conexiones"] = output

    def _show_process_connections(self):
        lines = {}
        try:
            for conn in psutil.net_connections(kind="inet"):
                pid = conn.pid
                if pid is None:
                    continue
                try:
                    name = psutil.Process(pid).name()
                except psutil.Error:
                    name = "desconocido"
                remote = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "-"
                lines.setdefault(pid, {"name": name, "remote": set()})
                if remote != "-":
                    lines[pid]["remote"].add(remote)
        except psutil.AccessDenied as exc:
            self._set_traffic(f"No hay permisos suficientes: {exc}")
            return

        output = ["PID  PROCESO  CONEXIONES REMOTAS"]
        for pid, data in sorted(lines.items()):
            remotes = ", ".join(sorted(data["remote"])) or "-"
            output.append(f"{pid:<5} {data['name']:<20} {remotes}")
        text = "\n".join(output)
        self._set_traffic(text)
        self._last_results["procesos_red"] = text

    def _start_pktmon(self):
        if self._busy:
            return
        pktmon = self._which("pktmon.exe")
        if not pktmon:
            self._set_traffic("Windows pktmon no está disponible.")
            return

        self._set_busy(True)
        self._set_traffic("Iniciando captura defensiva durante 30 segundos...")
        self.app.tasks.run_bg(
            self._pktmon_worker,
            on_done=self._on_pktmon_done,
            on_error=self._on_worker_error,
            name="pktmon-capture",
        )

    def _pktmon_worker(self):
        workdir = os.path.join(APP_DIR, "capturas")
        os.makedirs(workdir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pcapng = os.path.join(workdir, f"captura_{timestamp}.pcapng")

        subprocess.run(
            ["pktmon", "stop"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        subprocess.run(
            ["pktmon", "start", "--capture", "--packet-size", "0", "--comp"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        threading.Event().wait(30)
        subprocess.run(
            ["pktmon", "stop"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        subprocess.run(
            ["pktmon", "format", "PktMon.etl", "-o", pcapng],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

        converted = pcapng if os.path.exists(pcapng) else ""
        etl = os.path.abspath("PktMon.etl")
        return {"pcapng": converted, "etl": etl if os.path.exists(etl) else ""}

    def _on_pktmon_done(self, result):
        output = "Captura finalizada.\n"
        if result["pcapng"]:
            output += f"PCAPNG: {result['pcapng']}\n"
        elif result["etl"]:
            output += f"ETL: {result['etl']}\n"
            output += "Convierte el archivo con: pktmon format PktMon.etl -o captura.pcapng\n"
        else:
            output += "No se pudo generar el archivo. Ejecuta como Administrador.\n"
        self._set_traffic(output)
        self._last_results["tráfico"] = output
        self._set_busy(False)

    def _run_full_audit(self):
        if self._busy:
            return
        self._set_busy(True)
        self.app.tasks.run_bg(
            self._full_audit_worker,
            on_done=self._on_full_audit_done,
            on_error=self._on_worker_error,
            name="network-full-audit",
        )

    def _full_audit_worker(self):
        report = {
            "fecha": datetime.now().isoformat(),
            "adaptadores": self._get_adapters_report(),
            "gateway": self._get_gateway(),
            "arp": self._run_command(["arp", "-a"]),
            "rutas": self._run_command(["route", "print"]),
            "puertos": self._run_command(["netstat", "-ano"]),
            "wifi": self._run_command(["netsh", "wlan", "show", "networks", "mode=bssid"]),
        }
        self._last_results.update(report)
        return report

    def _get_adapters_report(self):
        result = []
        for name, addrs in psutil.net_if_addrs().items():
            stats = psutil.net_if_stats().get(name)
            result.append({
                "nombre": name,
                "activo": bool(stats and stats.isup),
                "velocidad_mbps": stats.speed if stats else 0,
                "direcciones": [
                    {"familia": str(address.family), "direccion": address.address}
                    for address in addrs
                ],
            })
        return result

    def _on_full_audit_done(self, report):
        self._set_busy(False)
        text = (
            f"Auditoría completada: {datetime.now():%Y-%m-%d %H:%M:%S}\n"
            f"Gateway: {report['gateway'] or '-'}\n"
            f"Adaptadores: {len(report['adaptadores'])}\n"
            f"Wi-Fi:\n{report['wifi']}\n"
        )
        self._set_output(self._local_text, text)

    def _export_report(self):
        report = {
            "aplicacion": APP_NAME,
            "generado": datetime.now().isoformat(),
            "gateway": self._get_gateway(),
            "adaptadores": self._get_adapters_report(),
            "resultados": self._last_results,
        }
        self._save_json(report, "SMR_Auditoria_Red")

    def _save_json(self, report, prefix):
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar informe JSON",
            initialdir=APP_DIR,
            initialfile=f"{prefix}_{datetime.now():%Y%m%d_%H%M}.json",
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("Todos", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
            self.app.log(f"Informe exportado: {path}", "ok")
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"No se pudo exportar:\n{exc}", parent=self)

    def _get_gateway(self):
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-NetRoute -AddressFamily IPv4 -PolicyStore ActiveStore | "
                 "Where-Object {$_.DestinationPrefix -eq '0.0.0.0/0'} | "
                 "Select-Object -First 1 -ExpandProperty NextHop)"],
                capture_output=True, text=True, timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return result.stdout.strip().splitlines()[0].strip() if result.stdout.strip() else ""
        except Exception:
            return ""

    def _run_command(self, command):
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return (result.stdout or result.stderr or "").strip() or f"Código de salida: {result.returncode}"
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"Error al ejecutar {command[0]}: {exc}"

    def _which(self, name):
        for directory in os.environ.get("PATH", "").split(os.pathsep):
            candidate = os.path.join(directory, name)
            if os.path.isfile(candidate):
                return candidate
        return ""

    def _set_busy(self, busy):
        self._busy = busy
        self._btn_cancel.configure(state="normal" if busy else "disabled")

    def _cancel(self):
        self._scan_cancel.set()
        self.app.log("Cancelación solicitada para las operaciones de red.", "warn")

    def _on_worker_error(self, exc, tb):
        self._set_busy(False)
        self.app.log(f"Error en la auditoría: {exc}", "err")

    def _open_web_dashboard(self):
        if self._web_server is None:
            try:
                self._web_server = ThreadingHTTPServer(("127.0.0.1", 8766), NetworkDashboardHandler)
                self._web_thread = threading.Thread(
                    target=self._web_server.serve_forever,
                    name="smr-network-dashboard",
                    daemon=True,
                )
                self._web_thread.start()
            except OSError as exc:
                messagebox.showerror(
                    APP_NAME,
                    f"No se pudo iniciar el panel web local:\n{exc}",
                    parent=self,
                )
                self._web_server = None
                return
        webbrowser.open("http://127.0.0.1:8766")

    def destroy(self):
        if self._web_server is not None:
            self._web_server.shutdown()
            self._web_server.server_close()
            self._web_server = None
        super().destroy()
