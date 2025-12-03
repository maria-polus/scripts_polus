"""
auvo_equipments_rcd.py
Script completo para buscar, filtrar e exportar equipamentos RCD da API Auvo para CSV.

Requisitos: requests
pip install requests
"""

import os
import sys
import csv
import requests
import json
import math
import calendar
from datetime import datetime, timedelta
from collections import defaultdict
from dotenv import load_dotenv

# Carregar variáveis de ambiente do arquivo .env
load_dotenv()

# --- CREDENCIAIS DA API DO AUVO ---
API_KEY = os.environ.get("AUVO_API_KEY", "")
API_TOKEN = os.environ.get("AUVO_API_TOKEN", "")

if not API_KEY or not API_TOKEN:
    print("❌ ERRO: Credenciais AUVO_API_KEY e AUVO_API_TOKEN não configuradas!")
    print("   Configure as variáveis de ambiente ou crie um arquivo .env")
    sys.exit(1)

# Nome da categoria que queremos buscar
NOME_CATEGORIA_FOCADA = "RCD"

# Filtro por nome (se quiser filtrar por nome específico, deixe vazio "" para pegar todos)
TERMO_CHAVE_NOME = ""


def save_to_csv(data_list, filename):
    """
    Salva uma lista de dicionários em um arquivo CSV.
    """
    if not data_list:
        print("A lista de dados está vazia. Nenhum arquivo CSV foi gerado.")
        return False

    fieldnames = list(data_list[0].keys())

    try:
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames, delimiter=';')
            writer.writeheader()
            writer.writerows(data_list)

        print(f"✅ Dados salvos com sucesso em: {os.path.abspath(filename)}")
        return True
    
    except Exception as e:
        print(f"❌ Erro ao salvar o arquivo CSV: {str(e)}")
        return False


class AuvoAPIClient:

    # Definindo os IDs de tipos de tarefa como atributo de classe
    TASK_TYPE_IDS = {
        'INSTALACAO_RCD': 139791,
        'INSTALACAO_EMD': 139423,
        'MANUTENCAO': 141150,
        'DESINSTALACAO': 143621
    }

    def __init__(self, api_key, api_token):
        self.base_url = "https://api.auvo.com.br/v2"
        self.api_key = api_key
        self.api_token = api_token
        self.access_token = None
        self.token_expiration = None
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": ""  
        }

    def authenticate(self):
        """Autentica na API e atualiza os headers automaticamente"""
        try:
            response = requests.post(
                f"{self.base_url}/login/",
                json={"apiKey": self.api_key, "apiToken": self.api_token}
            )
            response.raise_for_status()

            auth_data = response.json()["result"]
            if auth_data["authenticated"]:
                self.access_token = auth_data["accessToken"]
                self.token_expiration = datetime.strptime(
                    auth_data["expiration"], "%Y-%m-%d %H:%M:%S"
                )
                self.headers["Authorization"] = f"Bearer {self.access_token}"
                return True
            return False

        except (requests.exceptions.RequestException, KeyError) as e:
            print(f"Falha na autenticação: {str(e)}")
            return False

    def _check_token_validity(self):
        """Verifica e renova o token automaticamente"""
        if not self.access_token or datetime.now() >= self.token_expiration - timedelta(minutes=5):
            print("Renovando token de acesso...")
            return self.authenticate()
        return True


    def _make_request(self, method, endpoint, params=None):
        """Método interno para requisições com gerenciamento automático de token"""
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        try:
            response = requests.request(
                method=method,
                url=f"{self.base_url}{endpoint}",
                headers=self.headers,
                params=params,
                timeout=30
            )
            response.raise_for_status()
            return response.json()

        except requests.exceptions.HTTPError as e:
            print(f"Erro na API: {e.response.status_code} - {e.response.text}")
            return None

    def get_equipments(self, customer_id=None, active=True, category_id=None, page_size=100):
        """
        Busca equipamentos registrados na Auvo, permitindo filtrar por cliente, status e CATEGORIA.
        (Endpoint: /equipments)
        """
        all_equipments = []
        current_page = 1
        
        # 1. Configurar o filtro de busca (paramFilter)
        filter_payload = {"active": active}
        if customer_id is not None:
            filter_payload["associatedCustomerId"] = customer_id
        
        if category_id is not None:
            filter_payload["categoryId"] = category_id
            
        print(f"Buscando equipamentos com filtro: {json.dumps(filter_payload)}")

        while True:
            # 2. Configurar os parâmetros da requisição
            params = {
                "paramFilter": json.dumps(filter_payload),
                "page": current_page,
                "pageSize": page_size,
                "order": "asc",
                "selectfields": "id,name,identifier,associatedCustomerId,active,creationDate,description,categoryId" 
            }

            # 3. Fazer a requisição para o endpoint /equipments
            response = self._make_request("GET", "/equipments", params=params)
            
            # 4. Processar a resposta e a paginação
            if not response or not response.get("result", {}).get("entityList"):
                break

            all_equipments.extend(response["result"]["entityList"])

            paging_data = response["result"].get("pagedSearchReturnData", {})
            total_items = paging_data.get("totalItems", 0)
            page_size_used = paging_data.get("pageSize", page_size)
            
            total_pages = math.ceil(total_items / page_size_used) if page_size_used else 1
            
            if current_page >= total_pages:
                break
                
            current_page += 1
            
        print(f"Total de {len(all_equipments)} equipamentos encontrados.")
        return all_equipments
    
    def get_equipment_category_id_by_name(self, category_name):
        """
        Busca o ID numérico de uma categoria de equipamento pelo nome.
        Endpoint: /equipmentcategories
        """
        all_categories = []
        page = 1
        page_size = 100 
        
        while True:

            params = {
                "page": page,
                "pageSize": page_size
            }

            response = self._make_request("GET", "/equipmentcategories", params=params)

            if not response or not response.get("result", {}).get("entityList"):
                break

            all_categories.extend(response["result"]["entityList"])

            paging_data = response["result"].get("pagedSearchReturnData", {})
            total_items = paging_data.get("totalItems", 0)
            total_pages = math.ceil(total_items / page_size) if page_size else 1
            
            if page >= total_pages:
                break
                
            page += 1

        # Busca o ID na lista de categorias
        for category in all_categories:
            
            category_name_api = category.get('description') 
            
            print(f"DEBUG API Descrição: >>>{category_name_api}<<< (ID: {category.get('id')})")
            
            if category_name_api and category_name_api.strip().upper() == category_name.strip().upper():
                print(f"✅ ID da Categoria '{category_name}' encontrado: {category.get('id')}")
                return category.get("id")

        print(f"❌ Categoria '{category_name}' não encontrada no sistema Auvo.")
        return None


def main():
    """
    Função principal para buscar, filtrar e exportar o inventário de equipamentos RCD da Auvo para CSV.
    """
    # 1. Inicialização e Autenticação
    client = AuvoAPIClient(API_KEY, API_TOKEN)

    if not client.authenticate():
        print("❌ Não foi possível conectar e autenticar na API do Auvo. Verifique suas credenciais.")
        return

    print("✅ Autenticação bem-sucedida.")

    # 2. Encontrar o ID da Categoria 
    print(f"\nBuscando ID da categoria: {NOME_CATEGORIA_FOCADA}...")
    id_categoria = client.get_equipment_category_id_by_name(NOME_CATEGORIA_FOCADA)
    
    if not id_categoria:
        print(f" Não é possível continuar. A categoria '{NOME_CATEGORIA_FOCADA}' não foi encontrada.")
        return

    print(f"Iniciando busca de equipamentos na categoria ID {id_categoria} ({NOME_CATEGORIA_FOCADA})...")

    try:
        # 3. Buscar TODOS os Equipamentos da Categoria
        equipamentos_auvo_categoria = client.get_equipments(
            active=True,
            category_id=id_categoria 
        )

    except Exception as e:
        print(f" Ocorreu um erro durante a busca de equipamentos: {e}")
        return

    # 3.1. FILTRAGEM POR NOME (opcional)
    if TERMO_CHAVE_NOME:
        equipamentos_auvo_filtrados = [
            eq for eq in equipamentos_auvo_categoria 
            if eq.get("name") and TERMO_CHAVE_NOME.upper() in eq["name"].upper()
        ]
        print(f"✅ Total de {len(equipamentos_auvo_categoria)} equipamentos na categoria '{NOME_CATEGORIA_FOCADA}' encontrados.")
        print(f"✅ {len(equipamentos_auvo_filtrados)} equipamentos filtrados pelo termo chave '{TERMO_CHAVE_NOME}'.")
    else:
        equipamentos_auvo_filtrados = equipamentos_auvo_categoria
        print(f"✅ Total de {len(equipamentos_auvo_categoria)} equipamentos na categoria '{NOME_CATEGORIA_FOCADA}' encontrados.")

    # 4. Preparar e Limpar os Dados para CSV
    inventario_final = []
    
    for eq in equipamentos_auvo_filtrados: 
        
        # 4.1. Tratar o campo de Associação (ID do Cliente)
        customer_id = eq.get("associatedCustomerId")
        if customer_id is not None:
            status_associacao = customer_id
        else:
            status_associacao = "SEM ASSOCIAÇÃO" 
            
        # 4.2. Tratar o Identificador Único (MAC)
        identificador = eq.get("identifier") if eq.get("identifier") else "N/A"
        
        inventario_final.append({
            "ID_AUVO": eq.get("id"),
            "MAC": identificador,
            "ID_CLIENTE": status_associacao
        })
        
    print(f"\n✅ Total de {len(inventario_final)} registros finais prontos para exportação.")

    # 5. Salvar em Arquivo CSV
    base_dir = os.path.dirname(__file__)
    csv_dir = os.path.join(base_dir, "csv")
    os.makedirs(csv_dir, exist_ok=True) 

    if TERMO_CHAVE_NOME:
        filename = f"inventario_equipamentos_filtrados_{NOME_CATEGORIA_FOCADA.lower().replace(' ', '_')}_{TERMO_CHAVE_NOME.lower()}.csv"
    else:
        filename = f"inventario_equipamentos_{NOME_CATEGORIA_FOCADA.lower().replace(' ', '_')}.csv"
    
    csv_path = os.path.join(csv_dir, filename)

    save_to_csv(inventario_final, csv_path)
    print(f"✅ Arquivo CSV salvo com sucesso em '{csv_path}' como '{filename}'")


if __name__ == "__main__":
    try:
        import requests 
    except ImportError:
        print("A biblioteca 'requests' não está instalada. Execute: pip install requests")
        sys.exit(1)
        
    main()
