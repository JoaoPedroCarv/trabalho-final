"""Junta as rodadas de avaliação numa tabela, lado a lado (prompts e modelos).

Como rodar, a partir da raiz do projeto, depois de uma ou mais rodadas de avaliacao/avaliar.py:
    python avaliacao/comparar.py
"""
import json
from pathlib import Path

PASTA = Path(__file__).resolve().parent / "resultados"
COLUNAS = [("prompt", "prompt"), ("modelo", "modelo"), ("acerto_campos", "campos"), ("acerto_decisao", "decisão"),
           ("casos_perfeitos", "perfeitos"), ("erros_silenciosos", "silenciosos"), ("revisoes_a_mais", "rev. a mais"),
           ("acerto_peso_bruto_kg", "bruto"), ("acerto_tara_kg", "tara"),
           ("acerto_peso_liquido_kg", "líquido"), ("acerto_placa", "placa"), ("latencia_media_s", "latência s"),
           ("tokens_entrada_medio", "tok. entrada"), ("custo_medio_usd", "US$/ticket")]


def main():
    rodadas = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(PASTA.glob("*.json"))]
    if not rodadas:
        print("Nenhuma rodada ainda. Rode antes: python avaliacao/avaliar.py")
        return
    linhas = []
    for r in rodadas:
        linha = []
        for chave, _ in COLUNAS:
            v = r.get(chave, "")
            if chave == "casos_perfeitos":
                v = f"{v}/{r['casos']}"
            elif chave.startswith("acerto"):
                v = f"{v:.0%}"
            elif chave == "custo_medio_usd" and v != "":
                v = f"{v:.5f}"
            linha.append(str(v))
        linhas.append(linha)
    larguras = [max(len(t), *(len(x[i]) for x in linhas)) for i, (_, t) in enumerate(COLUNAS)]
    print("  ".join(t.ljust(w) for (_, t), w in zip(COLUNAS, larguras)))
    for x in linhas:
        print("  ".join(v.ljust(w) for v, w in zip(x, larguras)))


if __name__ == "__main__":
    main()
