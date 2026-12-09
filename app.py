import re, httpx, urllib.parse, socket, asyncio
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse, Response
import uvicorn

app = FastAPI()
SERPER_API_KEY = "b54cb5ddb18f932263fb11b48c9dc75ad030711c"

SITEURI_EXCLUSE = ["olx", "publi24", "okazii", "lajumate", "facebook", "instagram", "tiktok"]
ACCESORII_EXCLUSE = [
    "husa", "husă", "folie", "carcasa", "carcasă", "cablu", "incarcator", 
    "încărcător", "adaptor", "suport", "curea", "capac", "sticla", "sticlă",
    "protectie", "protecție", "geam", "baterie externa", "acumulator", "casti", "căști"
]

# Magazine verificate cu domeniile lor reale
MAGAZINE_CUNOSCUTE = {
    "emag": "emag.ro", "altex": "altex.ro", "flanco": "flanco.ro",
    "pc garage": "pcgarage.ro", "pcgarage": "pcgarage.ro", "vexio": "vexio.ro",
    "evomag": "evomag.ro", "badabum": "badabum.ro", "cel": "cel.ro",
    "forit": "forit.ro", "istyle": "istyle.ro", "flip": "flip.ro",
    "quickmobile": "quickmobile.ro", "itgalaxy": "itgalaxy.ro", "dwyn": "dwyn.ro"
}

CACHE_LINKURI = {}
CACHE_DOMENII_VALIDE = {}

def curata_pret(text):
    curat = re.sub(r'[^\d,.]', '', str(text))
    if ',' in curat and '.' in curat: curat = curat.replace('.', '').replace(',', '.')
    elif ',' in curat: curat = curat.replace(',', '.')
    try: return float(curat)
    except: return 0.0

def verifica_dns(domeniu):
    if domeniu in CACHE_DOMENII_VALIDE:
        return CACHE_DOMENII_VALIDE[domeniu]
    try:
        socket.gethostbyname(domeniu)
        CACHE_DOMENII_VALIDE[domeniu] = True
        return True
    except:
        CACHE_DOMENII_VALIDE[domeniu] = False
        return False

def obtine_domeniu(magazin, link_brut):
    if link_brut.startswith("http") and "google." not in link_brut:
        return urllib.parse.urlparse(link_brut).netloc.replace("www.", "")
    m_clean = magazin.lower().strip()
    if m_clean in MAGAZINE_CUNOSCUTE:
        return MAGAZINE_CUNOSCUTE[m_clean]
    if "." in m_clean and " " not in m_clean:
        return m_clean
    return None

@app.get("/")
async def home(): return FileResponse("index.html")

@app.get("/manifest.json")
async def get_manifest(): return FileResponse("manifest.json")

@app.get("/sw.js")
@app.get("/.well-known/assetlinks.json")
async def get_assetlinks():
    return FileResponse("assetlinks.json", media_type="application/json")

async def get_sw(): return FileResponse("sw.js", media_type="application/javascript")
@app.get("/icon.png")
async def get_icon():
    import zlib, struct
    w, h = 512, 512
    # Fundal #0f172a (R:15, G:23, B:42) si patrat central #38bdf8 (R:56, G:189, B:248)
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            if 128 <= x <= 384 and 128 <= y <= 384:
                raw.extend([56, 189, 248, 255])
            else:
                raw.extend([15, 23, 42, 255])
    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(raw))) + chunk(b'IEND', b'')
    return Response(content=png, media_type="image/png")

@app.get("/privacy", response_class=HTMLResponse)
async def privacy():
    return "<html><body style='font-family:sans-serif;background:#0f172a;color:#fff;padding:20px;'><h1>Politica de Confidentialitate - CevaLaOferta</h1><p>Aplicatia CevaLaOferta nu colecteaza si nu vinde date personale. Lista de favorite este salvata exclusiv local pe telefonul tau.</p><p>Contact: contact.cevalaoferta@gmail.com</p></body></html>"

@app.get("/mergi")
async def mergi_la_produs(domeniu: str, titlu: str):
    cheie = f"{domeniu}:{titlu}"
    if cheie in CACHE_LINKURI:
        return RedirectResponse(url=CACHE_LINKURI[cheie])

    url = "https" + "://" + "google.serper.dev" + "/search"
    payload = {"q": f"site:{domeniu} {titlu}", "gl": "ro", "hl": "ro", "num": 3}
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=headers, timeout=8.0)
            data = r.json()
            for item in data.get("organic", []):
                link_direct = item.get("link", "")
                if link_direct.startswith("http") and domeniu in link_direct:
                    CACHE_LINKURI[cheie] = link_direct
                    return RedirectResponse(url=link_direct)
    except:
        pass

    q_enc = urllib.parse.quote(titlu)
    return RedirectResponse(url="https" + f"://www.{domeniu}/search/{q_enc}")

@app.get("/api/cauta")
async def api_cauta(q: str):
    url = "https" + "://" + "google.serper.dev" + "/shopping"
    payload = {"q": q, "gl": "ro", "hl": "ro", "num": 40}
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    brut = []
    q_lower = q.lower()
    cauta_accesoriu = any(acc in q_lower for acc in ACCESORII_EXCLUSE)

    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=headers, timeout=10.0)
            data = r.json()
            for item in data.get("shopping", []):
                magazin = item.get("source", "").strip()
                titlu = item.get("title", "").strip()
                if not magazin or any(ex in magazin.lower() for ex in SITEURI_EXCLUSE):
                    continue
                if not cauta_accesoriu and any(acc in titlu.lower() for acc in ACCESORII_EXCLUSE):
                    continue

                pret = curata_pret(item.get("price", "0"))
                link_brut = str(item.get("link") or "").strip()
                domeniu = obtine_domeniu(magazin, link_brut)

                # Verificam daca domeniul este valid si exista pe internet inainte de afisare!
                if not domeniu or not verifica_dns(domeniu):
                    continue

                if link_brut.startswith("http") and "google." not in link_brut:
                    link_final = link_brut
                else:
                    link_final = f"/mergi?domeniu={urllib.parse.quote(domeniu)}&titlu={urllib.parse.quote(titlu)}"

                if pret > 0:
                    brut.append({"magazin": magazin, "titlu": titlu, "pret": pret, "link": link_final})
    except Exception as e:
        return [{"magazin": "EROARE", "titlu": str(e), "pret": 0.0, "link": "#"}]

    if len(brut) >= 3 and not cauta_accesoriu:
        preturi_sortate = sorted([x["pret"] for x in brut])
        median = preturi_sortate[len(preturi_sortate) // 2]
        brut = [x for x in brut if x["pret"] >= median * 0.25]
        

    return sorted(brut, key=lambda x: x["pret"])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
