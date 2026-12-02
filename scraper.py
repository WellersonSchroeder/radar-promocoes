"""
Radar de Promoções - verificador automático
Lê lojas.json, abre a página de promoções de cada loja, extrai os produtos
com preço riscado e grava tudo em data.json (lido pelo index.html).

Uso:  python scraper.py            (todas as lojas)
      python scraper.py Lacoste    (só uma loja, para testar)
"""
import json, re, sys, time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright

MAX_PRODUTOS = 80          # por loja
SCROLLS = 10               # quantas vezes rola a página para carregar mais produtos
TIMEOUT = 45000

PALAVRAS_PROMO = re.compile(
    r"(promo|saldo|sale|outlet|desconto|black.?friday|rebaixa|special.?price|oferta|liquida)", re.I)

# Código que roda dentro da página e encontra produtos com preço antigo + preço novo
EXTRATOR_JS = r"""
(max) => {
  const PR = /(?:€\s*)?(\d{1,3}(?:[.\s ]\d{3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*€|€\s*(\d{1,3}(?:[.\s ]\d{3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)/;
  const parse = (t) => {
    const m = (t || "").replace(/ /g, " ").match(PR);
    if (!m) return null;
    let s = (m[1] || m[2]).replace(/\s/g, "");
    const lc = s.lastIndexOf(","), ld = s.lastIndexOf(".");
    if (lc > -1 && ld > -1) s = lc > ld ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
    else if (lc > -1) s = s.replace(",", ".");
    else if (ld > -1 && s.length - ld - 1 === 3) s = s.replace(/\./g, "");
    const v = parseFloat(s);
    return isFinite(v) && v > 0 ? v : null;
  };
  const OLD = /(old|was|original|strike|before|crossed|list|compare|regular|antes|anterior|previous|initial|full|barred|rrp|pvp)/i;
  const cls = (e) => (typeof e.className === "string" ? e.className : (e.className && e.className.baseVal) || "");
  const isOld = (e) => {
    if (["DEL", "S", "STRIKE"].includes(e.tagName)) return true;
    if (e.closest("del,s,strike")) return true;
    if (OLD.test(cls(e))) return true;
    const td = getComputedStyle(e).textDecorationLine || "";
    return td.includes("line-through");
  };
  const ehPreco = (e) => {
    const t = e.textContent || "";
    return e.children.length <= 3 && t.length < 45 && PR.test(t);
  };

  const candidatos = [...document.querySelectorAll("body *")].filter(ehPreco);
  const antigos = candidatos.filter(isOld);
  const vistos = new Set();
  const out = [];

  for (const o of antigos) {
    const ov = parse(o.textContent);
    if (!ov) continue;
    let card = o.parentElement, nv = null;
    for (let i = 0; i < 9 && card && card !== document.body; i++, card = card.parentElement) {
      const precos = [...card.querySelectorAll("*")]
        .filter((e) => e !== o && !o.contains(e) && !e.contains(o) && ehPreco(e) && !isOld(e))
        .map((e) => parse(e.textContent))
        .filter((v) => v && v < ov);
      const temLink = card.closest("a[href]") || card.querySelector("a[href]");
      if (precos.length && temLink) { nv = Math.max(...precos); break; }
    }
    if (!nv || !card) continue;
    const pct = Math.round((1 - nv / ov) * 100);
    if (pct < 3 || pct > 95) continue;

    const a = card.closest("a[href]") || card.querySelector("a[href]");
    const link = a ? a.href : "";
    if (!link || vistos.has(link)) continue;
    vistos.add(link);

    const img = card.querySelector("img");
    let imagem = "";
    if (img) {
      imagem = img.currentSrc || img.src || img.getAttribute("data-src") || "";
      if ((!imagem || imagem.startsWith("data:")) && img.getAttribute("srcset"))
        imagem = img.getAttribute("srcset").split(",")[0].trim().split(" ")[0];
      if (imagem.startsWith("data:")) imagem = "";
    }
    let nome = (img && img.alt) || (a && (a.getAttribute("title") || a.getAttribute("aria-label"))) || "";
    if (!nome || nome.length < 3) {
      const linhas = (card.innerText || "").split("\n").map((l) => l.trim())
        .filter((l) => l.length > 3 && !/€|%/.test(l) && !/^(novo|new|promo|sale)$/i.test(l));
      nome = linhas.sort((x, y) => y.length - x.length)[0] || "";
    }
    out.push({ nome: nome.slice(0, 120), link, imagem, antes: ov, agora: nv, pct });
    if (out.length >= max) break;
  }
  return out;
}
"""

COOKIES = re.compile(r"(rejeitar|recusar|reject|decline|only necessary|apenas necess|aceitar|accept|concordo|permitir|allow all|entendi|ok)", re.I)


def fechar_cookies(page):
    for sel in ["#onetrust-reject-all-handler", "#onetrust-accept-btn-handler",
                "button#didomi-notice-disagree-button", "button#didomi-notice-agree-button"]:
        try:
            page.locator(sel).first.click(timeout=1500)
            return
        except Exception:
            pass
    try:
        page.get_by_role("button", name=COOKIES).first.click(timeout=2000)
    except Exception:
        pass


def rolar(page):
    for _ in range(SCROLLS):
        page.mouse.wheel(0, 2500)
        page.wait_for_timeout(700)


def descobrir_promo(page, site):
    """Abre a home e procura um link de promoções/saldos/outlet."""
    page.goto(site, timeout=TIMEOUT, wait_until="domcontentloaded")
    page.wait_for_timeout(2500)
    fechar_cookies(page)
    links = page.eval_on_selector_all(
        "a[href]", "els => els.map(a => [a.href, (a.innerText || a.getAttribute('aria-label') || '').trim()])")
    partes = urlparse(site).hostname.split(".")
    dominio = partes[-2] if len(partes) >= 2 else partes[0]
    for href, texto in links:
        if dominio not in urlparse(href).netloc:
            continue
        if PALAVRAS_PROMO.search(texto) or PALAVRAS_PROMO.search(urlparse(href).path):
            return href
    return None


def verificar(browser, loja):
    res = {"nome": loja["nome"], "cat": loja.get("cat", "Outros"), "site": loja["site"],
           "url": "", "status": "ok", "erro": "", "produtos": []}
    ctx = browser.new_context(
        locale="pt-PT", viewport={"width": 1366, "height": 900},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
    page = ctx.new_page()
    try:
        url = loja.get("promo") or descobrir_promo(page, loja["site"])
        if not url:
            res["status"] = "sem_link"
            res["erro"] = "Não encontrei página de promoções. Cole o link em 'promo' no lojas.json."
            return res
        res["url"] = url
        resp = page.goto(url, timeout=TIMEOUT, wait_until="domcontentloaded")
        if resp and resp.status >= 400:
            raise Exception(f"HTTP {resp.status} (site bloqueou ou link errado)")
        page.wait_for_timeout(3000)
        fechar_cookies(page)
        rolar(page)
        prods = page.evaluate(EXTRATOR_JS, MAX_PRODUTOS)
        prods.sort(key=lambda p: -p["pct"])
        res["produtos"] = prods
    except Exception as e:
        res["status"] = "erro"
        res["erro"] = str(e).split("\n")[0][:200]
    finally:
        ctx.close()
    return res


def main():
    lojas = json.load(open("lojas.json", encoding="utf-8"))
    if len(sys.argv) > 1:
        alvo = " ".join(sys.argv[1:]).lower()
        lojas = [l for l in lojas if l["nome"].lower() == alvo]
    resultados = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-blink-features=AutomationControlled"])
        for loja in lojas:
            t = time.time()
            r = verificar(browser, loja)
            print(f"{r['nome']:<18} {r['status']:<9} {len(r['produtos']):>3} produtos  "
                  f"({time.time()-t:.0f}s) {r['erro']}")
            resultados.append(r)
        browser.close()
    json.dump({"atualizado": datetime.now(timezone.utc).isoformat(), "lojas": resultados},
              open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
