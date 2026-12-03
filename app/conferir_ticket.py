"""Leitor de tickets de balança: interface em Gradio.

A interface só orquestra: a lógica fica em src/.
    src/extracao.py   prepara a entrada, chama o modelo e aplica as regras
    src/validacao.py  regras de revisão humana (conta, placa, data, campos)
    src/contexto.py   memória da conversa (janela)
    src/cliente.py    chamadas ao modelo, com retentativa, cache e registro de custo

Como rodar, a partir da pasta raiz do projeto:
    python app/conferir_ticket.py
e abra o endereço que aparecer no terminal (normalmente http://127.0.0.1:7860).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gradio as gr  # noqa: E402
from PIL import Image  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from src.cliente import chamar_modelo_stream  # noqa: E402
from src.config import PASTA_DADOS  # noqa: E402
from src.contexto import ler_historico_gradio, montar_historico  # noqa: E402
from src.extracao import EntradaInvalida, extrair_ticket  # noqa: E402
from src.prompts import carregar  # noqa: E402
from src.uso import custo  # noqa: E402
from src.validacao import CAMPOS, conta, kg  # noqa: E402

SISTEMA_CHAT, _ = carregar("assistente_v1")
MAX_TURNOS = 4                       # memória em janela: as últimas 4 trocas de pergunta e resposta
LADO_MAX = 1024                      # lado maior da imagem enviada ao modelo
TICKETS = PASTA_DADOS / "exemplos" / "tickets"
EXEMPLOS = [str(TICKETS / n) for n in ("demo_ok.png", "demo_divergente.png", "t03_trigo_foto.png")
            if (TICKETS / n).exists()]

ERRO_API = ("Não consegui falar com o modelo agora. Pode ser falta de internet, a API fora do ar ou a cota "
            "gratuita esgotada. Espere um minuto e tente de novo. Detalhe técnico: ")


def _valor(campo, valor):
    """Valor de um campo do jeito que o operador lê: pesos com ponto de milhar e 'não lido' quando vazio."""
    if valor is None:
        return "não lido"
    return f"{kg(valor)} kg" if campo.endswith("_kg") else str(valor)


def conferir(arquivo):
    """Recebe o arquivo enviado e devolve as saídas da tela, na ordem de 'outputs'."""
    try:
        res = extrair_ticket(arquivo, lado_max=LADO_MAX, etiqueta="app-conferir")
    except EntradaInvalida as erro:
        raise gr.Error(str(erro), title="Arquivo não aceito")
    except ValidationError:
        raise gr.Error("O modelo respondeu fora do formato esperado, mesmo depois de pedir a correção. "
                       "Tente de novo ou envie uma foto mais nítida.", title="Resposta inválida")
    except RuntimeError as erro:
        raise gr.Error(ERRO_API + str(erro)[:200], title="Modelo indisponível")

    t, r = res.ticket, res.resposta
    vista = None
    if res.imagens:
        vista = Image.open(res.imagens[0]).convert("RGB")
        vista.thumbnail((LADO_MAX, LADO_MAX))           # exatamente o tamanho que foi para o modelo

    if res.problemas:
        decisao = "## ⚠ Enviar para revisão humana\n" + "\n".join(f"- {p}" for p in res.problemas)
        gr.Warning("Este ticket precisa de revisão humana.", title="Atenção")
    else:
        decisao = "## ✔ Ticket conferido\nA conta fecha e todos os campos foram lidos. Pode seguir."

    campos = [[nome, _valor(c, getattr(t, c))] for c, nome in CAMPOS.items()]
    consumo = (f"Modelo `{r.modelo}` · {r.tok_entrada} tokens de entrada · {r.tok_saida} de saída · "
               f"{r.latencia:.1f} s · US$ {custo(r.provedor, r.tok_entrada, r.tok_saida, r.modelo):.5f}"
               + (" · resposta do cache" if r.do_cache else ""))
    estado = {"ticket": t.model_dump(), "problemas": res.problemas, "arquivo": Path(arquivo).name}
    return vista, decisao, campos, f"**Conferência:** {conta(t)}", consumo, estado


def _contexto_do_ticket(estado):
    """Os dados lidos viram texto e entram na conversa: o chat não depende da imagem continuar na memória."""
    t = estado["ticket"]
    linhas = [f"- {nome}: {_valor(c, t[c])}" for c, nome in CAMPOS.items()]
    regras = "; ".join(estado["problemas"]) or "nenhum problema, o ticket pode seguir"
    return (f"Dados lidos do ticket {estado['arquivo']}:\n" + "\n".join(linhas)
            + f"\nResultado das regras: {regras}")


def responder(mensagem, history, estado):
    """Chat sobre o ticket conferido. history vem do próprio Gradio; a janela escolhe o que reenviar."""
    if not estado:
        yield "Primeiro confira um ticket na aba **Conferir ticket**. Depois volte aqui para perguntar sobre ele."
        return
    historico = montar_historico(ler_historico_gradio(history), estrategia="janela", max_turnos=MAX_TURNOS)
    pergunta = f"{_contexto_do_ticket(estado)}\n\nPergunta do operador: {mensagem}"
    info, parcial = {}, ""
    try:
        for pedaco in chamar_modelo_stream(pergunta, sistema=SISTEMA_CHAT, historico=historico,
                                           etiqueta="app-chat", info=info):
            parcial += pedaco
            yield parcial
    except RuntimeError as erro:
        raise gr.Error(ERRO_API + str(erro)[:200], title="Modelo indisponível")
    yield (parcial + f"\n\n<sub>memória em janela: {len(historico)} mensagens reenviadas · "
           f"{info.get('tok_entrada', 0)} tokens de entrada · US$ {info.get('custo', 0):.5f}</sub>")


with gr.Blocks(title="Leitor de tickets de balança") as demo:
    estado = gr.State(None)          # o ticket conferido fica na sessão de cada usuário, nunca em variável global
    gr.Markdown("# Leitor de tickets de balança\n"
                "Envie a foto ou o PDF de um ticket de pesagem. O sistema lê os campos, confere se o peso bruto "
                "menos a tara dá o peso líquido e avisa quando o ticket precisa de revisão. "
                "**Não envie documentos com dados pessoais:** as imagens vão para uma API de plano gratuito.")
    with gr.Tab("Conferir ticket"):
        with gr.Row():
            with gr.Column(scale=1):
                arquivo = gr.File(label="Ticket (foto ou PDF)", file_types=["image", ".pdf"], type="filepath")
                botao = gr.Button("Conferir ticket", variant="primary")
                if EXEMPLOS:
                    gr.Examples([[e] for e in EXEMPLOS], inputs=[arquivo], label="Exemplos (tickets fictícios)")
                vista = gr.Image(label="O que o modelo recebeu", height=360, interactive=False)
            with gr.Column(scale=1):
                decisao = gr.Markdown()
                campos = gr.Dataframe(headers=["Campo", "Valor lido"], label="O que o sistema entendeu",
                                      interactive=False, wrap=True)
                calculo = gr.Markdown()
                consumo = gr.Markdown()
        botao.click(conferir, inputs=[arquivo], outputs=[vista, decisao, campos, calculo, consumo, estado],
                    api_name="conferir")
    with gr.Tab("Perguntar sobre o ticket"):
        gr.ChatInterface(
            responder,
            additional_inputs=[estado],
            examples=[["A conta do ticket fecha?"], ["Quantas sacas de 60 kg dá o peso líquido?"],
                      ["Por que este ticket foi para revisão?"]],
            cache_examples=False,
            description="Pergunte sobre o último ticket conferido. A conversa lembra das últimas 4 trocas.",
            api_name="perguntar",
        )


if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft(primary_hue="green"))
