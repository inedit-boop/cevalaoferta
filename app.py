import re, httpx, urllib.parse
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
import uvicorn

app = FastAPI()
SERPER_API_KEY = "b54cb5ddb18f932263fb11b48c9dc75ad030711c"

SITEURI_EXCLUSE = ["olx", "publi24", "okazii", "lajumate", "facebook", "instagram"]
ACCESORII_EXCLUSE = [
    "husa", "husă", "folie", "carcasa", "carcasă", "cablu", "incarcator", 
    "încărcător", "adaptor", "suport", "curea", "capac", "sticla", "sticlă",
    "protectie", "protecție", "geam", "baterie externa", "acumulator", "casti", "căști"
]

# Memorie rapida (cache) ca sa nu consumam credite la click-uri repetate
CACHE_LINKURI = {}

def curata_pret(text):
    curat = re.sub(r'[^\d,.]', '', str(text))
    if ',' in curat and '.' in curat: curat = curat.replace('.', '').replace(',', '.')
    elif ',' in curat: curat = curat.replace(',', '.')
    try: return float(curat)
    except: return 0.0

@app.get("/")
async def home(): return FileResponse("index.html")

@app.get("/manifest.json")
async def get_manifest(): return FileResponse("manifest.json")

@app.get("/sw.js")
async def get_sw(): return FileResponse("sw.js", media_type="application/javascript")

@app.get("/privacy", response_class=HTMLResponse)
async def privacy():
    return "<html><body style='font-family:sans-serif;background:#0f172a;color:#fff;padding:20px;'><h1>Politica de Confidentialitate - CevaLaOferta</h1><p>Aplicatia CevaLaOferta nu colecteaza si nu vinde date personale. Lista de favorite este salvata exclusiv local pe telefonul tau.</p><p>Contact: contact.cevalaoferta@gmail.com</p></body></html>"

@app.get("/mergi")
async def mergi_la_produs(magazin: str, titlu: str):
    cheie = f"{magazin}:{titlu}"
    if cheie in CACHE_LINKURI:
        return RedirectResponse(url=CACHE_LINKURI[cheie])

    # Cautam link-ul direct al produsului pe site-ul magazinului
    domeniu = magazin.lower().replace(" ", "")
    if "." not in domeniu:
        domeniu += ".ro"

    url = "https" + "://" + "google.serper.dev" + "/search"
    payload = {"q": f"site:{domeniu} {titlu}", "gl": "ro", "hl": "ro", "num": 3}
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=headers, timeout=8.0)
            data = r.json()
            rezultate_organice = data.get("organic", [])
            if rezultate_organice:
                link_direct = rezultate_organice[0].get("link")
                if link_direct:
                    CACHE_LINKURI[cheie] = link_direct
                    return RedirectResponse(url=link_direct)
    except:
        pass

    # Fallback: cautare directa pe site-ul magazinului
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
                magazin = item.get("source", "Magazin")
                titlu = item.get("title", "")
                titlu_lower = titlu.lower()

                if any(ex in magazin.lower() for ex in SITEURI_EXCLUSE):
                    continue
                if not cauta_accesoriu and any(acc in titlu_lower for acc in ACCESORII_EXCLUSE):
                    continue

                pret = curata_pret(item.get("price", "0"))
                link_brut = str(item.get("link") or "").strip()

                # Daca avem link direct curat, il folosim; altfel folosim ruta /mergi
                if link_brut.startswith("http") and "google." not in link_brut:
                    link_final = link_brut
                else:
                    link_final = f"/mergi?magazin={urllib.parse.quote(magazin)}&titlu={urllib.parse.quote(titlu)}"

                if pret > 0:
                    brut.append({
                        "magazin": magazin,
                        "titlu": titlu,
                        "pret": pret,
                        "link": link_final
                    })
    except Exception as e:
        return [{"magazin": "EROARE", "titlu": str(e), "pret": 0.0, "link": "#"}]

    if len(brut) >= 3 and not cauta_accesoriu:
        preturi_sortate = sorted([x["pret"] for x in brut])
        median = preturi_sortate[len(preturi_sortate) // 2]
        brut = [x for x in brut if x["pret"] >= median * 0.25]

    return sorted(brut, key=lambda x: x["pret"])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
