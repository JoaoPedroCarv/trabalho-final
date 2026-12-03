"""Avaliação automática: roda o conjunto de teste e mede o acerto por campo e da decisão.

Critério de acerto:
- campo: o valor lido é igual ao gabarito (avaliacao/casos.json). Pesos e datas comparados exatos;
  textos comparados sem diferença de maiúsculas, acentos e espaços. Campo ilegível certo = null no gabarito e null lido.
- decisão: "segue" ou "revisao" igual à do gabarito, depois das regras de src/validacao.py.
- caso perfeito: os 7 campos certos e a decisão certa.
- erro silencioso: algum campo errado e mesmo assim o ticket "segue" sem revisão. É o erro mais caro na operação.
- revisão a mais: o gabarito diz que o ticket segue, mas o sistema mandou para revisão. Custa tempo, não dinheiro.

Como rodar, a partir da raiz do projeto:
    python avaliacao/avaliar.py                                   # prompt v2, modelo padrão do .env
    python avaliacao/avaliar.py --prompt extracao_ticket_v1       # outra versão do prompt
    python avaliacao/avaliar.py --modelo gemini-flash-latest      # outro modelo do mesmo provedor
    python avaliacao/avaliar.py --casos t01 t05                   # só alguns casos
Cada rodada grava avaliacao/resultados/<rótulo>.csv; python avaliacao/comparar.py junta as rodadas numa tabela.
"""
import argparse
import csv
import json
import sys
import time
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pydantic import ValidationError  # noqa: E402

from src.config import PROVEDOR, PROVEDORES  # noqa: E402
from src.extracao import PROMPT_PADRAO, extrair_ticket  # noqa: E402
from src.uso import custo  # noqa: E402
from src.validacao import CAMPOS  # noqa: E402

PASTA_RESULTADOS = RAIZ / "avaliacao" / "resultados"


def _texto(v):
    """Normaliza texto para comparar: sem acentos, maiúsculas e espaços simples."""
    if v is None:
        return None
    sem_acento = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.upper().split())


def campo_certo(campo, lido, esperado):
    if campo.endswith("_kg"):
        return lido == esperado
    return _texto(lido) == _texto(esperado)


def avaliar(casos, prompt, modelo, pausa):
    """Roda cada caso e devolve uma linha de resultado por caso."""
    linhas = []
    for caso in casos:
        linha = {"id": caso["id"], "categoria": caso["categoria"], "decisao_esperada": caso["decisao"]}
        inicio = time.time()
        try:
            res = extrair_ticket(RAIZ / caso["arquivo"], prompt=prompt, modelo=modelo, etiqueta=f"aval-{prompt}",
                                 usar_cache=False)
        except (RuntimeError, ValidationError) as erro:
            linha.update(erro=f"{type(erro).__name__}: {str(erro)[:120]}", decisao_lida="erro", decisao_ok=False,
                         campos_ok=0, perfeito=False, latencia_s=round(time.time() - inicio, 2))
            linhas.append(linha)
            print(f"  {caso['id']}  ERRO  {linha['erro']}")
            continue
        t, r = res.ticket.model_dump(), res.resposta
        acertos = {c: campo_certo(c, t[c], caso["esperado"][c]) for c in CAMPOS}
        linha.update({f"ok_{c}": acertos[c] for c in CAMPOS})
        linha.update({f"lido_{c}": t[c] for c in CAMPOS})
        linha.update(erro_silencioso=not all(acertos.values()) and res.decisao == "segue",
                     revisao_a_mais=res.decisao == "revisao" and caso["decisao"] == "segue",
                     duvidosos=",".join(res.ticket.campos_duvidosos))
        linha.update(decisao_lida=res.decisao, decisao_ok=res.decisao == caso["decisao"],
                     campos_ok=sum(acertos.values()), perfeito=all(acertos.values()) and res.decisao == caso["decisao"],
                     problemas=" | ".join(res.problemas), modelo=r.modelo, tok_entrada=r.tok_entrada,
                     tok_saida=r.tok_saida, latencia_s=round(r.latencia, 2),
                     custo_usd=round(custo(r.provedor, r.tok_entrada, r.tok_saida, r.modelo), 6), erro="")
        linhas.append(linha)
        errados = [c for c, ok in acertos.items() if not ok]
        print(f"  {caso['id']}  campos {linha['campos_ok']}/7  decisão {res.decisao:<7} "
              f"({'ok' if linha['decisao_ok'] else 'ERRADA'})  {r.latencia:.1f} s"
              + (f"  errou: {', '.join(errados)}" if errados else "")
              + (f"  dúvida: {linha['duvidosos']}" if linha["duvidosos"] else "")
              + ("  ERRO SILENCIOSO" if linha["erro_silencioso"] else ""))
        time.sleep(pausa)
    return linhas


def resumir(linhas):
    """Médias da rodada: acerto por campo, da decisão, casos perfeitos, latência e custo."""
    n = len(linhas)
    validas = [x for x in linhas if not x.get("erro")]
    resumo = {"casos": n, "erros_api": n - len(validas),
              "acerto_campos": round(sum(x["campos_ok"] for x in linhas) / (7 * n), 3),
              "acerto_decisao": round(sum(x["decisao_ok"] for x in linhas) / n, 3),
              "casos_perfeitos": sum(x["perfeito"] for x in linhas),
              "erros_silenciosos": sum(bool(x.get("erro_silencioso")) for x in linhas),
              "revisoes_a_mais": sum(bool(x.get("revisao_a_mais")) for x in linhas)}
    for c in CAMPOS:
        resumo[f"acerto_{c}"] = round(sum(bool(x.get(f"ok_{c}")) for x in linhas) / n, 3)
    if validas:
        resumo["latencia_media_s"] = round(sum(x["latencia_s"] for x in validas) / len(validas), 2)
        resumo["tokens_entrada_medio"] = round(sum(x["tok_entrada"] for x in validas) / len(validas))
        resumo["tokens_saida_medio"] = round(sum(x["tok_saida"] for x in validas) / len(validas))
        resumo["custo_medio_usd"] = round(sum(x["custo_usd"] for x in validas) / len(validas), 6)
    return resumo


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt", default=PROMPT_PADRAO)
    ap.add_argument("--modelo", default=None, help="outro modelo do provedor principal (padrão: o do .env)")
    ap.add_argument("--casos", nargs="*", help="ids dos casos (padrão: todos)")
    ap.add_argument("--pausa", type=float, default=0.0, help="segundos entre chamadas (limite do plano gratuito)")
    ap.add_argument("--rotulo", default=None, help="nome do arquivo de resultado")
    args = ap.parse_args()

    casos = json.loads((RAIZ / "avaliacao" / "casos.json").read_text(encoding="utf-8"))
    if args.casos:
        casos = [c for c in casos if c["id"] in args.casos]
    modelo = args.modelo or PROVEDORES[PROVEDOR]["modelo"]
    rotulo = args.rotulo or f"{args.prompt}__{modelo}"
    print(f"Avaliando {len(casos)} casos · prompt {args.prompt} · modelo {modelo}\n")
    linhas = avaliar(casos, args.prompt, args.modelo, args.pausa)
    resumo = resumir(linhas) | {"prompt": args.prompt, "modelo": modelo, "rotulo": rotulo}

    PASTA_RESULTADOS.mkdir(parents=True, exist_ok=True)
    colunas = sorted({k for x in linhas for k in x}, key=lambda k: (k != "id", k))
    with open(PASTA_RESULTADOS / f"{rotulo}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colunas)
        w.writeheader()
        w.writerows(linhas)
    (PASTA_RESULTADOS / f"{rotulo}.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nAcerto dos campos: {resumo['acerto_campos']:.0%} · acerto da decisão: {resumo['acerto_decisao']:.0%} · "
          f"casos perfeitos: {resumo['casos_perfeitos']}/{resumo['casos']} · erros de API: {resumo['erros_api']}")
    print(f"Erros silenciosos (campo errado e ticket seguiu): {resumo['erros_silenciosos']} · "
          f"revisões a mais: {resumo['revisoes_a_mais']}")
    if "latencia_media_s" in resumo:
        print(f"Latência média: {resumo['latencia_media_s']} s · tokens médios: {resumo['tokens_entrada_medio']} de entrada, "
              f"{resumo['tokens_saida_medio']} de saída · custo médio: US$ {resumo['custo_medio_usd']:.5f} por ticket")
    print(f"Detalhe em avaliacao/resultados/{rotulo}.csv")


if __name__ == "__main__":
    main()
