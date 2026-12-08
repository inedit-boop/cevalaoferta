import asyncio, urllib.parse, re, httpx
from bs4 import BeautifulSoup
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse
import uvicorn

app = FastAPI()

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "ro-RO,ro;q=0.9,en;q=0.8"
}

def curata_pret(text):
    curat = re.sub(r'[^\d,.]', '', text)
    if ',' in curat and '.' in curat: curat = curat.replace('.', '').replace(',', '.')
    elif ',' in curat: curat = curat.replace(',', '.')
    try: return float(curat)
    except: return 0.0

async def cauta_emag(client, q):
    rez = []
    url = "https" + "://www.emag.ro/search/" + urllib.parse.quote(q)
    try:
        r = await client.get(url, timeout=10.0)
        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select(".card-item")[:5]:
            t = card.select_one(".card-v2-title")
            p = card.select_one(".product-new-price")
            if t and p:
                pret = curata_pret(p.get_text())
                if pret > 0:
                    rez.append({"magazin": "eMAG", "titlu": t.get_text(strip=True), "pret": pret, "link": t.get("href", "")})
    except: pass
    return rez

async def cauta_vexio(client, q):
    rez = []
    url = "https" + "://www.vexio.ro/cauta/?q=" + urllib.parse.quote(q)
    try:
        r = await client.get(url, timeout=10.0)
        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select("article.product")[:5]:
            t = card.select_one("h2 a, .name a")
            p = card.select_one(".price")
            if t and p:
                pret = curata_pret(p.get_text())
                link = t.get("href", "")
                if link and not link.startswith("http"): link = "https" + "://www.vexio.ro" + link
                if pret > 0:
                    rez.append({"magazin": "Vexio", "titlu": t.get_text(strip=True), "pret": pret, "link": link})
    except: pass
    return rez

async def cauta_pcgarage(client, q):
    rez = []
    url = "https" + "://www.pcgarage.ro/cauta/" + urllib.parse.quote(q)
    try:
        r = await client.get(url, timeout=10.0)
        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select(".product_box")[:5]:
            t = card.select_one(".product_box_name a")
            p = card.select_one(".price")
            if t and p:
                pret = curata_pret(p.get_text())
                if pret > 0:
                    rez.append({"magazin": "PC Garage", "titlu": t.get_text(strip=True), "pret": pret, "link": t.get("href", "")})
    except: pass
    return rez

async def cauta_flanco(client, q):
    rez = []
    url = "https" + "://www.flanco.ro/catalogsearch/result/?q=" + urllib.parse.quote(q)
    try:
        r = await client.get(url, timeout=10.0)
        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select(".product-item")[:5]:
            t = card.select_one(".product-item-link")
            p = card.select_one(".price")
            if t and p:
                pret = curata_pret(p.get_text())
                if pret > 0:
                    rez.append({"magazin": "Flanco", "titlu": t.get_text(strip=True), "pret": pret, "link": t.get("href", "")})
    except: pass
    return rez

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
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True) as client:
        rez = await asyncio.gather(
            cauta_emag(client, q),
            cauta_vexio(client, q),
            cauta_pcgarage(client, q),
            cauta_flanco(client, q)
        )
    return sorted([i for sub in rez for i in sub], key=lambda x: x["pret"])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
