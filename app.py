import re, httpx, urllib.parse
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse
import uvicorn

app = FastAPI()
SERPER_API_KEY = "b54cb5ddb18f932263fb11b48c9dc75ad030711c"

SITEURI_EXCLUSE = ["olx", "publi24", "okazii", "lajumate", "facebook", "instagram"]
ACCESORII_EXCLUSE = [
    "husa", "husă", "folie", "carcasa", "carcasă", "cablu", "incarcator", 
    "încărcător", "adaptor", "suport", "curea", "capac", "sticla", "sticlă",
    "protectie", "protecție", "geam", "baterie externa", "acumulator", "casti", "căști"
]

def curata_pret(text):
    curat = re.sub(r'[^\d,.]', '', str(text))
    if ',' in curat and '.' in curat: curat = curat.replace('.', '').replace(',', '.')
    elif ',' in curat: curat = curat.replace(',', '.')
    try: return float(curat)
    except: return 0.0

def curata_link(link, magazin, titlu):
    link = str(link or "").strip()
    if "google." in link and ("url=" in link or "q=" in link):
        parsed = urllib.parse.parse_qs(urllib.parse.urlparse(link).query)
        for param in ("url", "q"):
            if param in parsed and parsed[param][0].startswith("http") and "google." not in parsed[param][0]:
                return parsed[param][0]
    if link.startswith("http") and "google." not in link:
        return link
    q_prod = urllib.parse.quote(f"{magazin} {titlu}")
    return "https" + "://www.google.ro/search?q=" + q_prod

@app.get("/")
async def home(): return FileResponse("index.html")

@app.get("/manifest.json")
async def get_manifest(): return FileResponse("manifest.json")

@app.get("/sw.js")
async def get_sw(): return FileResponse("sw.js", media_type="application/javascript")

@app.get("/privacy", response_class=HTMLResponse)
async def privacy():
    return "<html><body style='font-family:sans-serif;background:#0f172a;color:#fff;padding:20px;'><h1>Politica de Confidentialitate - CevaLaOferta</h1><p>Aplicatia CevaLaOferta nu colecteaza si nu vinde date personale. Lista de favorite este salvata exclusiv local pe telefonul tau.</p><p>Contact: contact.cevalaoferta@gmail.com</p></body></html>"

@app.get("/api/cauta")
async def api_cauta(q: str):
    url = "https" + "://" + "google.serper.dev" + "/shopping"
    # Cerem 40 de rezultate ca sa avem destule telefoane dupa filtrarea huselor
    payload = {"q": q, "gl": "ro", "hl": "ro", "num": 40}
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    brut = []
    q_lower = q.lower()
    # Verificam daca utilizatorul chiar a cautat o husa/accesoriu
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
                # Excludem husele/accesoriile daca userul nu le-a cerut explicit
                if not cauta_accesoriu and any(acc in titlu_lower for acc in ACCESORII_EXCLUSE):
                    continue

                pret = curata_pret(item.get("price", "0"))
                link_brut = item.get("link") or item.get("productLink") or ""
                if pret > 0:
                    brut.append({
                        "magazin": magazin,
                        "titlu": titlu,
                        "pret": pret,
                        "poza": item.get("imageUrl", ""),
                        "link": curata_link(link_brut, magazin, titlu)
                    })
    except Exception as e:
        return [{"magazin": "EROARE", "titlu": str(e), "pret": 0.0, "link": "#"}]

    # Filtru inteligent anti-accesorii: eliminam ce e sub 25% din pretul median
    if len(brut) >= 3 and not cauta_accesoriu:
        preturi_sortate = sorted([x["pret"] for x in brut])
        median = preturi_sortate[len(preturi_sortate) // 2]
        brut = [x for x in brut if x["pret"] >= median * 0.25]

    return sorted(brut, key=lambda x: x["pret"])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
