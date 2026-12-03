"""Esquema Pydantic do ticket de pesagem: o contrato da resposta do modelo.

A classe vira um JSON Schema (TicketPesagem.model_json_schema()) que vai junto com o pedido ao modelo.
Na volta, TicketPesagem.model_validate(...) confere os campos e os tipos.
Todo campo aceita null: se o modelo não conseguir ler, ele diz "não encontrei" em vez de inventar,
e o ticket vai para revisão humana (src/validacao.py).
"""
import re

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


class TicketPesagem(BaseModel):
    # extra="forbid": se o modelo inventar uma chave, a validação falha e o cliente pede a correção
    model_config = ConfigDict(extra="forbid")

    numero: str | None = Field(description="número do ticket de pesagem, como impresso, com os zeros à esquerda")
    data: str | None = Field(description="data da pesagem no formato DD/MM/AAAA, sem a hora")
    placa: str | None = Field(description="placa do caminhão, só letras e números, sem hífen")
    produto: str | None = Field(description="produto pesado, como impresso (ex.: SOJA EM GRÃOS)")
    peso_bruto_kg: int | None = Field(description="peso bruto em quilos, número inteiro",
                                      validation_alias=AliasChoices("peso_bruto_kg", "peso_bruto", "bruto"))
    tara_kg: int | None = Field(description="tara em quilos, número inteiro",
                                validation_alias=AliasChoices("tara_kg", "tara"))
    peso_liquido_kg: int | None = Field(description="peso líquido em quilos, número inteiro",
                                        validation_alias=AliasChoices("peso_liquido_kg", "peso_liquido", "liquido"))
    # Versão 2: o modelo aponta o que leu com dúvida, e a regra manda o ticket para revisão (src/validacao.py)
    campos_duvidosos: list[str] = Field(default_factory=list,
                                        description="nomes dos campos lidos com dúvida, por exemplo ['placa']; "
                                                    "lista vazia quando tudo foi lido com segurança")

    @field_validator("peso_bruto_kg", "tara_kg", "peso_liquido_kg", mode="before")
    @classmethod
    def normalizar_peso(cls, valor):
        """Aceita '48.320 kg', '48320', 48320.0 e devolve 48320.

        Nos tickets brasileiros o ponto separa os milhares. Um texto como '48.320' vira 48320.
        Um número já convertido pelo modelo (48320 ou 48320.0) passa direto.
        """
        if valor is None or valor == "":
            return None
        if isinstance(valor, (int, float)):
            return int(round(valor))
        texto = re.sub(r"[^\d.,]", "", str(valor))
        if not texto:
            return None
        texto = texto.split(",")[0]          # vírgula seria decimal: quilos inteiros bastam
        return int(texto.replace(".", ""))

    @field_validator("placa", mode="before")
    @classmethod
    def normalizar_placa(cls, valor):
        """Deixa a placa em maiúsculas e sem hífen ou espaço: 'kmp-4821' vira 'KMP4821'."""
        if valor is None:
            return None
        placa = re.sub(r"[^A-Za-z0-9]", "", str(valor)).upper()
        return placa or None

    @field_validator("data", mode="before")
    @classmethod
    def normalizar_data(cls, valor):
        """Aceita a data em formatos comuns (com hora, ISO, outro separador) e devolve DD/MM/AAAA."""
        if valor is None:
            return None
        texto = str(valor).strip()
        iso = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto)
        br = re.search(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})", texto)
        if iso:
            ano, mes, dia = iso.groups()
        elif br:
            dia, mes, ano = br.groups()
            if len(ano) == 2:
                ano = "20" + ano
        else:
            return None
        return f"{int(dia):02d}/{int(mes):02d}/{ano}"

    @field_validator("campos_duvidosos", mode="before")
    @classmethod
    def lista_de_campos(cls, valor):
        """Aceita null ou um texto solto e devolve sempre uma lista."""
        if not valor:
            return []
        return [valor] if isinstance(valor, str) else list(valor)

    @field_validator("numero", "produto", mode="before")
    @classmethod
    def limpar_texto(cls, valor):
        """Tira espaços nas pontas; texto vazio vira null."""
        if valor is None:
            return None
        texto = str(valor).strip()
        return texto or None
