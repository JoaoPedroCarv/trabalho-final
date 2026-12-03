# Leitor de tickets de balança

Protótipo do Trabalho Orientado da disciplina Desenvolvimento de Aplicações Interativas com LLMs Multimodais
(Pós-Graduação em IA Generativa e Aplicações com LLMs, PUC Minas). Aluno: João Pedro Carvalho.

O operador da balança envia a **foto ou o PDF de um ticket de pesagem de caminhão**. Um LLM multimodal lê o
número, a data, a placa, o produto, o peso bruto, a tara e o peso líquido. O sistema confere se o peso bruto
menos a tara dá o peso líquido e manda para **revisão humana** os tickets com conta errada, campo ilegível,
placa fora do padrão ou data no futuro. Depois, dá para conversar sobre o ticket conferido.

![Tela de conferência](docs/prints/01_ticket_ok.png)

## Como instalar e rodar do zero

Precisa do Python 3.10 ou mais novo e de uma chave gratuita do Gemini (aistudio.google.com).

```bash
git clone https://github.com/JoaoPedroCarv/trabalho-final.git
cd trabalho-final
python -m venv .venv
.venv\Scripts\activate            # Windows  (no Mac e no Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # Windows  (no Mac e no Linux: cp .env.example .env)
```

Abra o arquivo `.env` e cole a sua chave em `GEMINI_API_KEY=`. Depois, sempre a partir da pasta raiz:

```bash
python app/conferir_ticket.py
```

Abra http://127.0.0.1:7860, clique num dos exemplos e em **Conferir ticket**.
No Windows, se a ativação do ambiente der erro de "execução de scripts desabilitada", rode uma vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` no PowerShell.

## Avaliação

O conjunto de teste tem 20 tickets sintéticos com o gabarito em `avaliacao/casos.json`: casos limpos, fotos,
borrados, desbotados, em baixa resolução, com conta errada, tara ilegível, placa inválida, data no futuro,
PDF, pesos em toneladas, outro layout, tentativa de injeção de prompt e uma imagem que não é ticket.

```bash
python avaliacao/avaliar.py                                    # prompt e modelo em uso
python avaliacao/avaliar.py --prompt extracao_ticket_v1        # outra versão do prompt
python avaliacao/avaliar.py --modelo gemini-flash-latest       # outro modelo
python avaliacao/comparar.py                                   # tabela com todas as rodadas
python avaliacao/gerar_tickets.py                              # recria os tickets sintéticos
```

Os resultados de cada rodada ficam em `avaliacao/resultados/`.

## Estrutura

| Pasta ou arquivo | Conteúdo |
| --- | --- |
| `app/conferir_ticket.py` | Interface em Gradio: aba de conferência e aba de perguntas sobre o ticket |
| `src/extracao.py` | O caminho único da extração, usado pela tela e pela avaliação |
| `src/esquemas.py` | `TicketPesagem`, o esquema Pydantic que valida a resposta do modelo |
| `src/validacao.py` | Regras de revisão humana |
| `src/cliente.py` | Chamadas ao modelo com retentativa, provedor reserva, cache e registro de custo |
| `src/contexto.py` | Memória da conversa em janela |
| `src/uso.py` | Registro de tokens, latência e custo em `logs/uso.csv` |
| `prompts/` | Prompts versionados (`extracao_ticket_v1.md`, `extracao_ticket_v2.md`, `assistente_v1.md`) |
| `avaliacao/` | Casos de teste, gerador dos tickets sintéticos e scripts de avaliação |
| `dados/exemplos/tickets/` | Tickets sintéticos, sem dados pessoais |
| `REGISTRO_IA.md` | Registro do uso de assistentes de IA |

## Dados e privacidade

Todos os tickets são sintéticos, gerados por `avaliacao/gerar_tickets.py`, com empresa, placas e
transportadoras fictícias. Nenhum ticket real foi usado, porque as imagens vão para uma API de plano
gratuito. Não envie tickets reais com dados de motoristas ou clientes.

## Créditos

A estrutura e o cliente do modelo (`src/cliente.py`, `src/contexto.py`, `src/documentos.py`, `src/midia.py`,
`src/prompts.py`, `src/uso.py`) vêm do projeto `projeto-multimodal` das aulas do Prof. Maurício Rodrigues da Silva,
adaptado para o domínio de tickets de balança. O desenvolvimento teve apoio do Claude Code, registrado em `REGISTRO_IA.md`.
