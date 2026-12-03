"""Extração do ticket de pesagem: junta preparação da entrada, chamada ao modelo e regras.

É a função que a interface (app/conferir_ticket.py) e a avaliação (avaliacao/avaliar.py) usam,
para que a tela e os testes rodem exatamente o mesmo caminho.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

from src.cliente import Resposta, chamar_modelo
from src.contexto import eh_imagem, eh_pdf
from src.documentos import preparar_pdf
from src.esquemas import TicketPesagem
from src.midia import mensagem
from src.prompts import carregar
from src.validacao import conferir

PROMPT_PADRAO = os.getenv("PROMPT_EXTRACAO", "extracao_ticket_v2")   # versão em uso; troque no .env para comparar


class EntradaInvalida(ValueError):
    """Arquivo que o sistema não sabe ler (formato errado, PDF vazio). A mensagem vai para o usuário."""


@dataclass
class Resultado:
    ticket: TicketPesagem
    problemas: list[str]
    resposta: Resposta
    imagens: list = field(default_factory=list)    # o que foi enviado ao modelo, para mostrar na tela

    @property
    def decisao(self):
        return "revisao" if self.problemas else "segue"


def preparar(arquivo):
    """Recebe o caminho de uma imagem ou PDF e devolve (texto extra, lista de imagens) para a mensagem."""
    if not arquivo or not Path(arquivo).exists():
        raise EntradaInvalida("Envie a foto do ticket ou um PDF antes de conferir.")
    if eh_imagem(arquivo):
        return "", [arquivo]
    if eh_pdf(arquivo):
        texto, imagens = preparar_pdf(arquivo, max_paginas=2)
        if not texto.strip() and not imagens:
            raise EntradaInvalida("O PDF está vazio.")
        return f"\n\nConteúdo do PDF:\n{texto}", imagens
    raise EntradaInvalida(f"Formato {Path(arquivo).suffix or 'sem extensão'} não suportado. Use PNG, JPG, WEBP ou PDF.")


def extrair_ticket(arquivo, prompt=PROMPT_PADRAO, modelo=None, lado_max=1024, etiqueta="extracao", usar_cache=True):
    """Lê o ticket com o modelo e aplica as regras. Devolve um Resultado.

    prompt: nome do arquivo em prompts/ (sem .md), para comparar versões
    modelo: outro modelo do provedor principal, para comparar modelos
    Erros da API chegam como RuntimeError; resposta fora do esquema, como ValidationError.
    """
    extra, imagens = preparar(arquivo)
    sistema, usuario = carregar(prompt)
    r = chamar_modelo(mensagem(usuario + extra, imagens, lado_max=lado_max), esquema=TicketPesagem,
                      sistema=sistema, max_tokens=400, etiqueta=etiqueta, modelo=modelo, usar_cache=usar_cache)
    return Resultado(r.conteudo, conferir(r.conteudo), r, imagens)
