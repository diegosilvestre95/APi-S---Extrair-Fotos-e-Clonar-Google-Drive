"""
╔══════════════════════════════════════════════════════════╗
║   DOWNLOADER: Camisetas Brazil (Yupoo) → Google Drive    ║
║   Categoria: Brazil (ID: 66245) — 241 álbuns / 3 páginas ║
╚══════════════════════════════════════════════════════════╝

COMO USAR:
1. Instale as dependências:
   pip install requests google-auth google-auth-oauthlib google-api-python-client

2. Configure o Google Drive API:
   a. Acesse: https://console.cloud.google.com/
   b. Crie um projeto → Ative a "Google Drive API"
   c. Crie credenciais → OAuth 2.0 → Tipo: App de computador
   d. Baixe o JSON e salve como "credentials.json" na mesma pasta deste script

3. Execute:
   python yupoo_brazil_to_drive.py

Na primeira execução, abrirá o navegador para autorizar o acesso ao Drive.
As imagens serão salvas na pasta "Camisetas Brazil - Yupoo" no seu Google Drive.
"""

import os
import re
import time
import json
import requests
from pathlib import Path

# ── CONFIGURAÇÕES ──────────────────────────────────────────────────
USUARIO_YUPOO   = "zhouchangliang"
CATEGORIA_ID    = "66245"          # Brazil (Seleção)
TOTAL_PAGINAS   = 3                # 241 álbuns em 3 páginas
PASTA_DRIVE     = "Camisetas Brazil - Yupoo"
PASTA_LOCAL     = "imagens_brazil" # Pasta temporária local
QUALIDADE       = "medium"         # "small" | "medium" | "large"
DELAY_REQUISICAO = 1.0             # segundos entre requests (evita bloqueio)
# ───────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": f"https://x.yupoo.com/photos/{USUARIO_YUPOO}/categories/{CATEGORIA_ID}?isSubCate=true",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ═══════════════════════════════════════════════════════════════════
#  PARTE 1: SCRAPING DO YUPOO
# ═══════════════════════════════════════════════════════════════════

def obter_ids_albuns():
    """Coleta todos os IDs de álbuns da categoria Brazil (3 páginas)."""
    print("\n📋 Buscando lista de álbuns da categoria Brazil...")
    ids_albuns = []

    for pagina in range(1, TOTAL_PAGINAS + 1):
        url = (
            f"https://x.yupoo.com/photos/{USUARIO_YUPOO}/categories/{CATEGORIA_ID}"
            f"?isSubCate=true&page={pagina}"
        )
        print(f"   → Página {pagina}/{TOTAL_PAGINAS}: {url}")

        resp = SESSION.get(url, timeout=15)
        resp.raise_for_status()

        # Extrai IDs de álbuns do HTML
        padrao = rf'href="https://x\.yupoo\.com/photos/{USUARIO_YUPOO}/albums/(\d+)'
        encontrados = re.findall(padrao, resp.text)
        encontrados = list(dict.fromkeys(encontrados))  # remove duplicados mantendo ordem
        ids_albuns.extend(encontrados)
        print(f"      ✓ {len(encontrados)} álbuns encontrados nesta página")
        time.sleep(DELAY_REQUISICAO)

    ids_albuns = list(dict.fromkeys(ids_albuns))
    print(f"\n✅ Total de álbuns coletados: {len(ids_albuns)}")
    return ids_albuns


def obter_titulo_album(html):
    """Extrai o título do álbum do HTML."""
    m = re.search(r'<title>([^|<]+)', html)
    if m:
        titulo = m.group(1).strip()
        # Remove caracteres inválidos para nome de pasta
        titulo = re.sub(r'[\\/:*?"<>|]', '-', titulo)
        return titulo[:80]  # máximo 80 caracteres
    return "album_sem_titulo"


def obter_fotos_do_album(album_id):
    """Retorna lista de (photo_id, nome_arquivo) para um álbum."""
    url = (
        f"https://x.yupoo.com/photos/{USUARIO_YUPOO}/albums/{album_id}"
        f"?uid=1&isSubCate=true&referrercate={CATEGORIA_ID}"
    )
    resp = SESSION.get(url, timeout=15)
    resp.raise_for_status()

    titulo = obter_titulo_album(resp.text)

    # Padrão de imagem: photo.yupoo.com/zhouchangliang/{photo_id}/small.jpg
    padrao_foto = rf'photo\.yupoo\.com/{USUARIO_YUPOO}/([a-f0-9]+)/small\.jpg'
    photo_ids = list(dict.fromkeys(re.findall(padrao_foto, resp.text)))

    return titulo, photo_ids


def baixar_imagem(photo_id, caminho_destino):
    """Faz download de uma imagem pelo photo_id."""
    url = f"https://photo.yupoo.com/{USUARIO_YUPOO}/{photo_id}/{QUALIDADE}.jpg"
    try:
        resp = SESSION.get(url, timeout=20)
        resp.raise_for_status()
        with open(caminho_destino, "wb") as f:
            f.write(resp.content)
        return True
    except Exception as e:
        print(f"      ⚠️  Erro ao baixar {photo_id}: {e}")
        return False


# ═══════════════════════════════════════════════════════════════════
#  PARTE 2: UPLOAD PARA O GOOGLE DRIVE
# ═══════════════════════════════════════════════════════════════════

def autenticar_drive():
    """Autentica com Google Drive via OAuth2."""
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
    except ImportError:
        print("\n❌ Bibliotecas do Google não encontradas!")
        print("   Execute: pip install google-auth google-auth-oauthlib google-api-python-client")
        raise

    SCOPES = ["https://www.googleapis.com/auth/drive"]
    creds = None

    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists("credentials.json"):
                print("\n❌ Arquivo 'credentials.json' não encontrado!")
                print("   Siga as instruções no topo deste script para configurar.")
                raise FileNotFoundError("credentials.json não encontrado")
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())

    service = build("drive", "v3", credentials=creds)
    print("✅ Google Drive autenticado com sucesso!")
    return service


def criar_pasta_drive(service, nome, parent_id=None):
    """Cria uma pasta no Google Drive e retorna seu ID."""
    metadata = {
        "name": nome,
        "mimeType": "application/vnd.google-apps.folder",
    }
    if parent_id:
        metadata["parents"] = [parent_id]

    pasta = service.files().create(body=metadata, fields="id").execute()
    return pasta["id"]


def upload_imagem_drive(service, caminho_local, nome_arquivo, pasta_id):
    """Faz upload de um arquivo de imagem para o Drive."""
    from googleapiclient.http import MediaFileUpload

    metadata = {"name": nome_arquivo, "parents": [pasta_id]}
    media = MediaFileUpload(caminho_local, mimetype="image/jpeg", resumable=False)

    try:
        service.files().create(
            body=metadata,
            media_body=media,
            fields="id"
        ).execute()
        return True
    except Exception as e:
        print(f"      ⚠️  Erro no upload de {nome_arquivo}: {e}")
        return False


# ═══════════════════════════════════════════════════════════════════
#  EXECUÇÃO PRINCIPAL
# ═══════════════════════════════════════════════════════════════════

def main():
    print("=" * 60)
    print("  DOWNLOADER: Camisetas Brazil → Google Drive")
    print("=" * 60)

    # Cria pasta local temporária
    pasta_local = Path(PASTA_LOCAL)
    pasta_local.mkdir(exist_ok=True)

    # ── Autenticar Drive primeiro ──────────────────────────────────
    print("\n🔐 Autenticando no Google Drive...")
    service = autenticar_drive()

    # Cria pasta raiz no Drive
    print(f"\n📁 Criando pasta '{PASTA_DRIVE}' no Google Drive...")
    pasta_raiz_id = criar_pasta_drive(service, PASTA_DRIVE)
    print(f"   ID da pasta: {pasta_raiz_id}")

    # ── Coleta álbuns ──────────────────────────────────────────────
    ids_albuns = obter_ids_albuns()

    total_imagens     = 0
    total_com_sucesso = 0
    albuns_processados = 0

    # ── Processa cada álbum ────────────────────────────────────────
    print(f"\n🚀 Iniciando download e upload de {len(ids_albuns)} álbuns...\n")

    for i, album_id in enumerate(ids_albuns, 1):
        print(f"[{i:03d}/{len(ids_albuns)}] Álbum ID {album_id}...")

        try:
            titulo, photo_ids = obter_fotos_do_album(album_id)
        except Exception as e:
            print(f"   ⚠️  Erro ao acessar álbum {album_id}: {e}")
            time.sleep(DELAY_REQUISICAO)
            continue

        if not photo_ids:
            print(f"   ⚠️  Nenhuma foto encontrada no álbum")
            time.sleep(DELAY_REQUISICAO)
            continue

        print(f"   📸 {titulo} — {len(photo_ids)} foto(s)")

        # Cria pasta do álbum no Drive
        pasta_album_id = criar_pasta_drive(service, f"{i:03d} - {titulo}", pasta_raiz_id)

        # Cria pasta local do álbum
        pasta_album_local = pasta_local / f"{i:03d}_{album_id}"
        pasta_album_local.mkdir(exist_ok=True)

        for j, photo_id in enumerate(photo_ids, 1):
            nome_arquivo = f"{photo_id}.jpg"
            caminho_local = pasta_album_local / nome_arquivo
            total_imagens += 1

            # Baixa a imagem
            ok = baixar_imagem(photo_id, caminho_local)
            if ok:
                # Upload para Drive
                ok_drive = upload_imagem_drive(service, caminho_local, nome_arquivo, pasta_album_id)
                if ok_drive:
                    total_com_sucesso += 1
                    print(f"      ✅ [{j}/{len(photo_ids)}] {nome_arquivo} → Drive")
                # Remove arquivo local após upload
                caminho_local.unlink(missing_ok=True)

            time.sleep(0.3)  # pequena pausa entre imagens

        albuns_processados += 1
        time.sleep(DELAY_REQUISICAO)

    # ── Resumo final ───────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  ✅ CONCLUÍDO!")
    print(f"  Álbuns processados : {albuns_processados}/{len(ids_albuns)}")
    print(f"  Imagens enviadas   : {total_com_sucesso}/{total_imagens}")
    print(f"  Pasta no Drive     : '{PASTA_DRIVE}'")
    print("=" * 60)
    print("\n🔗 Acesse seu Google Drive para ver as imagens!")


if __name__ == "__main__":
    main()
