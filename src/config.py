"""Configuração do projeto: provedores, modelos, preços e leitura das chaves.

Nunca escreva uma chave de API neste arquivo. As chaves ficam no arquivo .env,
que não vai para o GitHub (veja .env.example).
"""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]      # pasta raiz do projeto
load_dotenv(RAIZ / ".env")                      # lê o .env, se existir

# Provedor principal; os outros com chave cadastrada viram reserva
PROVEDOR = os.getenv("PROVEDOR", "gemini")

# Todos aceitam o formato da API de chat da OpenAI: muda o endereço, o modelo e a chave.
# O modelo do Gemini pode ser trocado no .env (MODELO_GEMINI) sem mexer no código.
PROVEDORES = {
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "chave": "GEMINI_API_KEY",
               "modelo": os.getenv("MODELO_GEMINI", "gemini-3.1-flash-lite"), "max_imagens": 10,
               # Modelos com raciocínio: sem isto, o "pensamento" consome o max_tokens e a resposta sai cortada
               "extra": {"reasoning_effort": "none"}},
    "groq": {"base_url": "https://api.groq.com/openai/v1", "chave": "GROQ_API_KEY",
             "modelo": "qwen/qwen3.8-27b", "max_imagens": 3},
    "openai": {"base_url": None, "chave": "OPENAI_API_KEY",
               "modelo": "gpt-4o-mini", "max_imagens": 10},
}

# Preços de referência em US$ por milhão de tokens (entrada, saída), os mesmos do projeto das aulas (nov. 2026).
# Confira a página de preços do provedor antes de usar numa estimativa real.
# Quando um modelo tem preço próprio, acrescente em PRECOS_MODELO: ele tem prioridade sobre o preço do provedor.
PRECOS = {"gemini": (0.75, 3.75), "groq": (0.80, 4.00), "openai": (0.15, 0.60)}
PRECOS_MODELO = {}

PASTA_LOGS = RAIZ / "logs"
PASTA_DADOS = RAIZ / "dados"
PASTA_PROMPTS = RAIZ / "prompts"


def ler_chave(nome):
    """Lê a chave do .env ou das variáveis de ambiente. Nunca imprime a chave."""
    return os.getenv(nome) or None


def chaves_disponiveis():
    """Devolve os provedores que têm chave cadastrada, sem mostrar as chaves."""
    return [p for p, cfg in PROVEDORES.items() if ler_chave(cfg["chave"])]
