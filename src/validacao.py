"""Regras de negócio do ticket: decidem se ele segue sozinho ou vai para revisão humana.

O esquema (src/esquemas.py) garante o formato; estas regras conferem se os valores fazem sentido juntos.
Qualquer problema manda o ticket para revisão: a máquina sugere, a pessoa decide nos casos duvidosos.
"""
import re
from datetime import datetime

from src.esquemas import TicketPesagem

TOLERANCIA_KG = 20            # diferença aceita entre (bruto - tara) e o líquido impresso
PESO_BRUTO_MAXIMO = 74_000    # acima disso nenhum caminhão roda legalmente (rodotrem): leitura errada
PESO_BRUTO_MINIMO = 3_000     # abaixo disso não é caminhão carregado: provável "48.320" lido como 48
PLACA_ANTIGA = re.compile(r"^[A-Z]{3}\d{4}$")           # ABC1234
PLACA_MERCOSUL = re.compile(r"^[A-Z]{3}\d[A-Z]\d{2}$")   # ABC1D23
CAMPOS = {"numero": "número do ticket", "data": "data", "placa": "placa", "produto": "produto",
          "peso_bruto_kg": "peso bruto", "tara_kg": "tara", "peso_liquido_kg": "peso líquido"}


def kg(n: int) -> str:
    """Formata quilos no padrão brasileiro: 48320 vira '48.320'."""
    return f"{n:,}".replace(",", ".")


def conferir(ticket: TicketPesagem, hoje: datetime | None = None) -> list[str]:
    """Devolve a lista de problemas encontrados. Lista vazia: o ticket pode seguir automaticamente."""
    hoje = hoje or datetime.now()
    valores = ticket.model_dump()
    faltando = [nome for campo, nome in CAMPOS.items() if valores[campo] is None]
    if len(faltando) == len(CAMPOS):
        return ["nenhum campo de ticket foi encontrado: a imagem parece não ser um ticket de pesagem"]
    problemas = [f"campo não lido: {nome}" for nome in faltando]
    duvidosos = [CAMPOS[c] for c in ticket.campos_duvidosos if c in CAMPOS and valores[c] is not None]
    if duvidosos:
        problemas.append(f"leitura duvidosa, confira na imagem: {', '.join(duvidosos)}")

    if ticket.placa and not (PLACA_ANTIGA.match(ticket.placa) or PLACA_MERCOSUL.match(ticket.placa)):
        problemas.append(f"placa {ticket.placa} fora do padrão (ABC1234 ou ABC1D23)")

    if ticket.data:
        try:
            if datetime.strptime(ticket.data, "%d/%m/%Y").date() > hoje.date():
                problemas.append(f"data {ticket.data} está no futuro")
        except ValueError:
            problemas.append(f"data {ticket.data} inválida")

    bruto, tara, liquido = ticket.peso_bruto_kg, ticket.tara_kg, ticket.peso_liquido_kg
    if bruto is not None and tara is not None:
        if bruto <= tara:
            problemas.append(f"tara ({kg(tara)} kg) maior ou igual ao peso bruto ({kg(bruto)} kg)")
        elif liquido is not None and abs((bruto - tara) - liquido) > TOLERANCIA_KG:
            diferenca = (bruto - tara) - liquido
            problemas.append(f"conta não fecha: bruto menos tara dá {kg(bruto - tara)} kg, o ticket diz {kg(liquido)} kg "
                             f"(diferença de {kg(abs(diferenca))} kg, tolerância {TOLERANCIA_KG} kg)")
    if bruto is not None and bruto < PESO_BRUTO_MINIMO:
        problemas.append(f"peso bruto de {bruto} kg baixo demais para um caminhão: provável erro de leitura")
    if bruto is not None and bruto > PESO_BRUTO_MAXIMO:
        problemas.append(f"peso bruto de {kg(bruto)} kg acima do máximo possível: provável erro de leitura")
    return problemas


def conta(ticket: TicketPesagem) -> str:
    """Texto da conferência para mostrar na tela, por exemplo: 48.320 - 15.870 = 32.450 kg (ticket: 32.450 kg)."""
    bruto, tara, liquido = ticket.peso_bruto_kg, ticket.tara_kg, ticket.peso_liquido_kg
    if bruto is None or tara is None:
        return "Não dá para conferir a conta: falta o peso bruto ou a tara."
    texto = f"{kg(bruto)} − {kg(tara)} = {kg(bruto - tara)} kg"
    if liquido is not None:
        texto += f" · no ticket: {kg(liquido)} kg"
    return texto
