#!/usr/bin/env python3
"""Vigía de Morena en Chiapas (sin IA).

Cada 5 minutos lee Google Noticias (RSS público) con búsquedas sobre las
coordinaciones de Morena en Chiapas, Tuxtla Gutiérrez y Tapachula. Si aparece
una nota nueva que cumpla el filtro, deja un aviso:
  - un "issue" en este repositorio asignado al dueño (llega como correo y
    notificación de la app de GitHub), y
  - un mensaje de Telegram, solo si existen los secretos TELEGRAM_TOKEN y
    TELEGRAM_CHAT_ID (nunca están en el código).
Guarda lo ya visto en vistos.json para no repetir avisos.
"""
import json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
VISTOS = os.path.join(AQUI, "vistos.json")
SALIDA = os.path.join(AQUI, "nuevos.json")

BUSQUEDAS = [
    'Morena coordinador Tuxtla',
    'Morena coordinadora Tuxtla',
    'Morena coordinador Tapachula',
    'Morena coordinadora Tapachula',
    'Morena coordinaciones municipales Chiapas',
    'Morena "defensa de la transformación" Chiapas',
    'Morena encuesta coordinación Chiapas',
    'Morena coordinadores distritales Chiapas',
]
LUGAR = re.compile(r"chiapas|tuxtla|tapachula")
TEMA = re.compile(r"coordinad|coordinacion|defensa de la transformacion|encuesta|"
                  r"aspirante|candidat|resultado|abanderad|perfil")
PARTIDO = re.compile(r"morena|4t|cuarta transformacion")
MAX_HORAS = 48


def llano(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return t.lower()


def leer(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (vigia-morena)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def buscar(q):
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:2d")
           + "&hl=es-419&gl=MX&ceid=MX:es-419")
    raiz = ET.fromstring(leer(url))
    for it in raiz.iter("item"):
        yield {
            "id": it.findtext("guid") or it.findtext("link"),
            "titulo": (it.findtext("title") or "").strip(),
            "enlace": it.findtext("link") or "",
            "fecha": it.findtext("pubDate") or "",
            "medio": it.findtext("source") or "",
        }


def cumple(n):
    t = llano(n["titulo"])
    if not (LUGAR.search(t) and TEMA.search(t) and PARTIDO.search(t)):
        return False
    try:
        edad = time.time() - parsedate_to_datetime(n["fecha"]).timestamp()
        return edad < MAX_HORAS * 3600
    except Exception:
        return True


def telegram(nuevos):
    tok, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return
    lineas = ["Morena publicó algo sobre Chiapas:"]
    for n in nuevos[:8]:
        lineas.append(f"• {n['titulo']}\n{n['enlace']}")
    datos = urllib.parse.urlencode({"chat_id": chat, "text": "\n\n".join(lineas),
                                    "disable_web_page_preview": "true"}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", datos, timeout=20)
    except Exception as e:  # nunca imprimir el token
        print("Telegram falló:", type(e).__name__)


def main():
    vistos = {}
    if os.path.exists(VISTOS):
        with open(VISTOS) as f:
            vistos = json.load(f)
    primera_vez = not os.path.exists(VISTOS)
    nuevos, fallas = [], 0
    for q in BUSQUEDAS:
        try:
            for n in buscar(q):
                if n["id"] in vistos or not cumple(n):
                    continue
                vistos[n["id"]] = n["titulo"]
                if not any(x["titulo"] == n["titulo"] for x in nuevos):
                    nuevos.append(n)
        except Exception as e:
            fallas += 1
            print("Búsqueda falló:", q, type(e).__name__)
    if fallas == len(BUSQUEDAS):
        sys.exit("Ninguna búsqueda respondió")
    # recortar memoria a los 2000 más recientes
    vistos = dict(list(vistos.items())[-2000:])
    with open(VISTOS, "w") as f:
        json.dump(vistos, f, ensure_ascii=False, indent=0)
    if primera_vez:
        print(f"Primera corrida: {len(nuevos)} notas guardadas como ya vistas, sin aviso.")
        nuevos = []
    with open(SALIDA, "w") as f:
        json.dump(nuevos, f, ensure_ascii=False)
    print(f"Notas nuevas que cumplen: {len(nuevos)}")
    for n in nuevos:
        print("-", n["titulo"])
    if os.environ.get("PRUEBA") == "true":
        nuevos = [{"id": "prueba", "titulo": "PRUEBA del vigía: así te llegará el aviso cuando Morena publique sobre Chiapas",
                   "enlace": "https://news.google.com/search?q=Morena%20Chiapas%20coordinador&hl=es-419&gl=MX&ceid=MX:es-419",
                   "fecha": "", "medio": "Vigía"}]
        with open(SALIDA, "w") as f:
            json.dump(nuevos, f, ensure_ascii=False)
    if nuevos:
        telegram(nuevos)


if __name__ == "__main__":
    main()
