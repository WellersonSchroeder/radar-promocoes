name: Verificar promoções

on:
  schedule:
    - cron: "17 7,13,19 * * *"   # 3x por dia (hora UTC)
  workflow_dispatch:              # botão "Run workflow" para rodar na hora

permissions:
  contents: write

jobs:
  verificar:
    runs-on: ubuntu-latest
    timeout-minutes: 40
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Instalar Playwright
        run: |
          pip install playwright
          python -m playwright install --with-deps chromium

      - name: Verificar lojas
        run: python scraper.py

      - name: Guardar resultados
        run: |
          git config user.name "radar-bot"
          git config user.email "radar-bot@users.noreply.github.com"
          git add data.json
          git commit -m "Atualiza promoções" || echo "Sem mudanças"
          git push
