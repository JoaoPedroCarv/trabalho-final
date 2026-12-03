# Instruções para agentes de código (GitHub Copilot e outros)

Este é um projeto acadêmico de aplicação multimodal com LLMs (PUC Minas). Siga estas regras ao sugerir ou editar código.

## Regras que nunca podem ser quebradas
- Nunca escreva chaves de API, senhas ou tokens no código, em comentários ou em exemplos. As chaves ficam no arquivo `.env`, lido por `src/config.py`.
- Nunca altere o `.gitignore` para remover `.env`, `logs/` ou `dados/privados/`.
- Toda chamada a um modelo passa por `src/cliente.py` (`chamar_modelo`). Não crie clientes da OpenAI, Groq ou Gemini em outros arquivos: é ali que estão a retentativa, o provedor reserva, o cache e o registro de uso.
- Não envie dados pessoais (CPF, endereço, documentos de terceiros) para APIs de plano gratuito.
- As interfaces em `app/` não têm lógica de negócio: elas só chamam funções de `src/`. Nada de chamar o modelo direto de dentro da interface.
- Nunca guarde o histórico de conversa em variável global num app Gradio: ela seria compartilhada entre usuários. Use o histórico que o Gradio entrega à função ou `gr.State`.

## Organização
- `src/config.py`: provedores, modelos, preços e leitura das chaves.
- `src/cliente.py`: chamadas ao modelo (`chamar_modelo`, `chamar_modelo_stream`), com retentativa, reserva, cache e registro.
- `src/esquemas.py`: classe Pydantic `TicketPesagem`, o contrato da resposta.
- `src/validacao.py`: regras de revisão humana (conta bruto menos tara, placa, data, campos não lidos).
- `src/extracao.py`: `extrair_ticket`, o caminho único usado pela interface e pela avaliação.
- `src/contexto.py`: memória da conversa em janela e leitura do histórico do Gradio.
- `src/documentos.py` e `src/midia.py`: PDFs e imagens prontos para o modelo.
- `src/uso.py`: registro de tokens, latência e custo em `logs/uso.csv`.
- `prompts/`: prompts versionados em Markdown, com as seções `## sistema` e `## usuario`.
- `app/conferir_ticket.py`: interface em Gradio. Rode a partir da raiz: `python app/conferir_ticket.py`.
- `avaliacao/`: casos de teste (`casos.json`), gerador dos tickets sintéticos e scripts de avaliação.

## Avaliação
- Antes e depois de mudar um prompt ou o modelo, rode `python avaliacao/avaliar.py` e registre os números.

## Estilo
- Python 3.10 ou mais novo, com type hints simples.
- Comentários e mensagens ao usuário em português do Brasil.
- Funções pequenas, com docstring dizendo o que recebem e o que devolvem.
- Ao criar uma função nova em `src/`, explique em uma frase no início do arquivo onde ela se encaixa.

## Antes de concluir uma tarefa
- Rode o script afetado e mostre a saída.
- Liste os arquivos alterados e o motivo de cada alteração, para o registro em `REGISTRO_IA.md`.
