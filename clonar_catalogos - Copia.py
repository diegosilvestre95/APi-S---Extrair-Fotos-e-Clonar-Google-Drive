import os
import time
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# ── CONFIGURAÇÕES ──────────────────────────────────────────────────
# IDs extraídos dos links dos catálogos
CATALOGOS = {
    "Catálogo 1": "1-MyG6dD7Pm54qU5ZBCfC4XIHgJR2lsXA",
    "Catálogo 2": "11N0YSxgnXPSvjPVWqGiS9NqrC7xdKTJr",
    "Catálogo 3": "11yO8zRRClYc6A7SyNkv61MUVFnMhp6V8"
}
NOME_PASTA_RAIZ = "Meus Catálogos Clonados"
SCOPES = ["https://www.googleapis.com/auth/drive"]
# ───────────────────────────────────────────────────────────────────

def autenticar():
    """Autentica no Google Drive usando as credenciais existentes."""
    creds = None
    # Reutiliza o token.json gerado anteriormente
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists("credentials.json"):
                raise FileNotFoundError("Arquivo 'credentials.json' não encontrado na pasta!")
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())
            
    return build("drive", "v3", credentials=creds)

def obter_id_se_existir(service, nome, parent_id):
    """Verifica se um arquivo ou pasta com este nome já existe no destino."""
    query = f"name = '{nome}' and '{parent_id}' in parents and trashed = false"
    results = service.files().list(q=query, fields="files(id)").execute().get('files', [])
    return results[0]['id'] if results else None

def criar_ou_obter_pasta(service, nome, parent_id=None):
    """Cria uma pasta ou retorna o ID se ela já existir."""
    existente_id = obter_id_se_existir(service, nome, parent_id) if parent_id else None
    if existente_id:
        return existente_id
    
    metadata = {"name": nome, "mimeType": "application/vnd.google-apps.folder"}
    if parent_id: 
        metadata["parents"] = [parent_id]
        
    folder = service.files().create(body=metadata, fields="id").execute()
    return folder.get("id")

def clonar_recursivo(service, folder_id, destino_id):
    """Percorre as pastas e copia apenas o que ainda não foi clonado."""
    try:
        query = f"'{folder_id}' in parents and trashed = false"
        items = service.files().list(q=query, fields="files(id, name, mimeType)").execute().get("files", [])

        for item in items:
            # Verifica se o item já existe na pasta de destino para evitar duplicados
            if obter_id_se_existir(service, item["name"], destino_id):
                print(f"    ⏩ Pulando (já existe): {item['name']}")
                continue

            if item["mimeType"] == "application/vnd.google-apps.folder":
                print(f"  📂 Criando subpasta: {item['name']}")
                # Cria a subpasta no seu drive e continua a clonagem dentro dela
                nova_subpasta = criar_ou_obter_pasta(service, item["name"], destino_id)
                clonar_recursivo(service, item["id"], nova_subpasta)
            else:
                print(f"    📄 Copiando: {item['name']}")
                try:
                    # Realiza a cópia física do arquivo para sua conta
                    copy_body = {"name": item["name"], "parents": [destino_id]}
                    service.files().copy(fileId=item["id"], body=copy_body).execute()
                except Exception as e:
                    print(f"    ❌ Erro ao copiar {item['name']}: {e}")
    except Exception as e:
        print(f"⚠️ Erro de acesso na pasta {folder_id}: {e}")

def main():
    print("=" * 60)
    print("🚀 INICIANDO/RETOMANDO CLONAGEM DE DRIVE PARA DRIVE")
    print("   (Você pode parar com CTRL+C e continuar depois)")
    print("=" * 60)
    
    service = autenticar()
    
    # Busca a pasta principal para saber se já começamos o trabalho antes
    raiz_query = f"name = '{NOME_PASTA_RAIZ}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    raiz_results = service.files().list(q=raiz_query).execute().get('files', [])
    
    if raiz_results:
        raiz_id = raiz_results[0]['id']
        print(f"📁 Pasta '{NOME_PASTA_RAIZ}' encontrada. Verificando novos arquivos...")
    else:
        raiz_id = criar_ou_obter_pasta(service, NOME_PASTA_RAIZ)
        print(f"📁 Criada nova pasta raiz: {NOME_PASTA_RAIZ}")

    for nome_exibicao, folder_id in CATALOGOS.items():
        print(f"\n📦 Processando {nome_exibicao}...")
        # Cria ou acessa a pasta do catálogo específico (ex: Catálogo 1)
        pasta_catalogo_id = criar_ou_obter_pasta(service, nome_exibicao, raiz_id)
        clonar_recursivo(service, folder_id, pasta_catalogo_id)

    print("\n✅ PROCESSO CONCLUÍDO COM SUCESSO!")

if __name__ == "__main__":
    main()