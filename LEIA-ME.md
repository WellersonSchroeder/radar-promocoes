# Radar de Promoções

Verifica automaticamente as lojas 3x por dia e mostra os produtos com preço riscado.

## Ficheiros
- `lojas.json`: lista de lojas. Em `promo` pode colar o link da página de saldos/outlet. Vazio = o script procura sozinho na home.
- `scraper.py`: o verificador (Python + Playwright).
- `index.html`: o painel que abre no celular.
- `.github/workflows/verificar.yml`: agenda a verificação no GitHub (grátis).

## Ativar (uma vez, ~10 min)
1. Crie um repositório no GitHub (pode ser privado) e suba todos os ficheiros, incluindo a pasta `.github`.
2. Em **Settings > Actions > General > Workflow permissions**, marque **Read and write permissions**.
3. Em **Actions**, abra "Verificar promoções" e clique **Run workflow**. Em ~10 min aparece o `data.json`.
4. Em **Settings > Pages**, escolha *Deploy from a branch*, branch `main`, pasta `/ (root)`.
   O painel fica em `https://SEU-USUARIO.github.io/NOME-DO-REPO/`. Adicione à tela inicial do celular.
   (GitHub Pages em repositório privado exige plano pago. Se for gratuito, deixe o repositório público.)

## Rodar no seu PC (opcional)
```
pip install playwright
python -m playwright install chromium
python scraper.py            # todas as lojas
python scraper.py Lacoste    # só uma, para testar
python -m http.server        # depois abra http://localhost:8000
```

## Se uma loja der erro
- **Sem link**: abra o site, entre na página de saldos e cole o endereço em `promo` no `lojas.json`.
- **HTTP 403 / timeout**: a loja bloqueia robôs vindos de servidores (comum em Nike, Zara, Adidas).
  Rodar no seu PC costuma resolver, porque usa a sua internet.
- **0 produtos estando em promoção**: o site mostra preços de um jeito diferente. Me mande o nome da loja que ajusto.
