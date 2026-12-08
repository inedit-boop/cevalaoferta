import asyncio, urllib.parse, re
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse
from playwright.async_api import async_playwright
import uvicorn

app = FastAPI()

def curata_pret(text):
    curat = re.sub(r'[^\d,.]', '', text)
    if ',' in curat and '.' in curat: curat = curat.replace('.', '').replace(',', '.')
    elif ',' in curat: curat = curat.replace(',', '.')
    try: return float(curat)
    except: return 0.0

async def cauta_site(context, nume, url, card_sel, titlu_sel, pret_sel, prefix=""):
    rezultate = []
    page = await context.new_page()
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=25000)
        await page.wait_for_selector(card_sel, timeout=8000)
        for card in (await page.query_selector_all(card_sel))[:4]:
            t = await card.query_selector(titlu_sel)
            p = await card.query_selector(pret_sel)
            if t and p:
                pret = curata_pret(await p.inner_text())
                link = await t.get_attribute("href")
                if link and not link.startswith("http"): link = prefix + link
                if pret > 0:
                    rezultate.append({"magazin": nume, "titlu": (await t.inner_text()).strip(), "pret": pret, "link": link})
    except: pass
    finally: await page.close()
    return rezultate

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
    eq = urllib.parse.quote(q)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--disable-blink-features=AutomationControlled"])
        ctx = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36")
        rez = await asyncio.gather(
            cauta_site(ctx, "eMAG", "https" + "://www.emag.ro/search/" + eq, ".card-item", ".card-v2-title", ".product-new-price"),
            cauta_site(ctx, "PC Garage", "https" + "://www.pcgarage.ro/cauta/" + eq, ".product_box", ".product_box_name a", ".price"),
            cauta_site(ctx, "Vexio", "https" + "://www.vexio.ro/cauta/?q=" + eq, "article.product", "h2 a, .name a", ".price", "https" + "://www.vexio.ro"),
            cauta_site(ctx, "Altex", "https" + "://altex.ro/cauta/?q=" + eq, "li.Products-item", "a.Product-name", ".Price-int", "https" + "://altex.ro"),
            cauta_site(ctx, "Flanco", "https" + "://www.flanco.ro/catalogsearch/result/?q=" + eq, ".product-item", ".product-item-link", ".price")
        )
        await browser.close()
    return sorted([i for sub in rez for i in sub], key=lambda x: x["pret"])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
