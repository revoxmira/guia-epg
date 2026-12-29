#!/usr/bin/env python3
"""Descarga la guía XMLTV de TDTChannels (TV) y OndaChannels (radio)
y regenera assets/epg.json con el formato que usa la Guía EPG:
{"as_of": iso, "fuente": str, "tv": [{"n": canal, "e": [[ini, fin, titulo, desc, genero], ...]}], "radio": [...]}
Sin dependencias: solo biblioteca estándar.
"""
import gzip, json, os, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

FUENTES = {
    "tv": "https://www.tdtchannels.com/epg/TV.xml.gz",
    "radio": "https://www.ondachannels.com/epg/RADIO.xml.gz",
}

def epoch(s):
    # XMLTV: 20261229120000 +0100
    s = s.strip()
    fmt = "%Y%m%d%H%M%S %z" if " " in s else "%Y%m%d%H%M%S"
    dt = datetime.strptime(s, fmt)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())

def texto(elem, tag):
    e = elem.find(tag)
    return (e.text or "").strip() if e is not None and e.text else ""

def descargar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "guia-epg panchomira.es"})
    with urllib.request.urlopen(req, timeout=120) as r:
        datos = r.read()
    if datos[:2] == b"\x1f\x8b":
        datos = gzip.decompress(datos)
    return datos

def convertir(xml_bytes):
    raiz = ET.fromstring(xml_bytes)
    canales = {}
    for p in raiz.iter("programme"):
        canal = p.get("channel", "").strip()
        if not canal:
            continue
        try:
            ini, fin = epoch(p.get("start", "")), epoch(p.get("stop", ""))
        except Exception:
            continue
        if fin <= ini:
            continue
        titulo = texto(p, "title") or "Sin título"
        desc = texto(p, "desc")
        genero = texto(p, "category").upper()
        canales.setdefault(canal, []).append([ini, fin, titulo, desc, genero])
    salida = []
    for nombre in sorted(canales, key=str.casefold):
        eventos = sorted(canales[nombre])
        # fuera duplicados exactos de inicio
        vistos, limpios = set(), []
        for e in eventos:
            if e[0] in vistos:
                continue
            vistos.add(e[0]); limpios.append(e)
        if limpios:
            salida.append({"n": nombre, "e": limpios})
    return salida

def main():
    resultado = {
        "as_of": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "fuente": "TDTChannels / OndaChannels",
    }
    for clave, url in FUENTES.items():
        canales = convertir(descargar(url))
        if len(canales) < 10:
            print(f"ERROR: {clave} solo trae {len(canales)} canales; no se toca la guía.", file=sys.stderr)
            return 1
        resultado[clave] = canales
        print(f"{clave}: {len(canales)} canales, {sum(len(c['e']) for c in canales)} programas")
    destino = os.path.join(os.path.dirname(__file__), "..", "assets", "epg.json")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, separators=(",", ":"))
    print("assets/epg.json actualizado:", resultado["as_of"])
    return 0

if __name__ == "__main__":
    sys.exit(main())
