"""Preparação de mídia: imagem para data URL e mensagem com imagens (base: projeto das aulas, Encontro 2)."""
import base64
import io

from PIL import Image


def imagem_para_data_url(imagem, lado_max=1024, qualidade=85):
    """Recebe um caminho ou uma imagem PIL; reduz o lado maior para lado_max e devolve uma data URL JPEG em base64."""
    img = imagem if isinstance(imagem, Image.Image) else Image.open(imagem)
    img = img.convert("RGB")
    img.thumbnail((lado_max, lado_max))          # mantém a proporção; só reduz
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=qualidade)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def parte_imagem(imagem, lado_max=1024):
    return {"type": "image_url", "image_url": {"url": imagem_para_data_url(imagem, lado_max)}}


def parte_texto(texto):
    return {"type": "text", "text": texto}


def mensagem(texto, imagens=(), rotulos=None, lado_max=1024):
    """Monta o conteúdo multimodal com as imagens ANTES do texto e, se houver rótulos, um rótulo antes de cada imagem."""
    partes = []
    for i, img in enumerate(imagens):
        if rotulos:
            partes.append(parte_texto(f"{rotulos[i]}:"))
        partes.append(parte_imagem(img, lado_max))
    partes.append(parte_texto(texto))
    return partes
