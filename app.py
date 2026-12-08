import re, httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse
import uvicorn

app = FastAPI()
SERPER_API_KEY = "b54cb5ddb18f932263fb11b48c9dc75ad030711c"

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

@app.get("/api/cauta")
async def api_cauta(q: str):
    url = "https" + "://" + "google.serper.dev" + "/shopping"
    payload = {"q": q, "gl": "ro", "hl": "ro", "num": 20}
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    rezultate = []
    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=headers, timeout=10.0)
            data = r.json()
            for item in data.get("shopping", []):
                pret = curata_pret(item.get("price", "0"))
                if pret > 0:
                    rezultate.append({
                        "magazin": item.get("source", "Magazin"),
                        "titlu": item.get("title", ""),
                        "pret": pret,
                        "link": item.get("link", "")
                    })
    except Exception as e:
        return [{"magazin": "EROARE", "titlu": str(e), "pret": 0.0, "link": "#"}]
    return sorted(rezultate, key=lambda x: x["pret"])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
