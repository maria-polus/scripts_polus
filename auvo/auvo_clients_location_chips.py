"""
auvo_clients_location.py
Script completo para buscar informações de localização dos clientes da API Auvo e exportar para CSV.

Requisitos: requests
pip install requests
"""

import os
import sys
import csv
import requests
import json
import math
from datetime import datetime, timedelta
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

    def get_customers(self, active=True, page_size=100):
        """
        Busca todos os clientes registrados na Auvo.
        (Endpoint: /customers)
        """
        all_customers = []
        current_page = 1
        
        filter_payload = {"active": active}
        print(f"Buscando clientes com filtro: {json.dumps(filter_payload)}")

        while True:
            params = {
                "paramFilter": json.dumps(filter_payload),
                "page": current_page,
                "pageSize": page_size,
                "order": "asc"
            }

            response = self._make_request("GET", "/customers", params=params)
            
            if not response or not response.get("result", {}).get("entityList"):
                break

            all_customers.extend(response["result"]["entityList"])

            paging_data = response["result"].get("pagedSearchReturnData", {})
            total_items = paging_data.get("totalItems", 0)
            page_size_used = paging_data.get("pageSize", page_size)
            
            total_pages = math.ceil(total_items / page_size_used) if page_size_used else 1
            
            if current_page >= total_pages:
                break
                
            current_page += 1
            
        print(f"✅ Total de {len(all_customers)} clientes encontrados.")
        return all_customers

    def get_customer_by_id(self, customer_id):
        """
        Busca informações detalhadas de um cliente específico pelo ID.
        (Endpoint: /customers/{id})
        """
        response = self._make_request("GET", f"/customers/{customer_id}")
        
        if response and response.get("result"):
            return response["result"]
        return None


def main():
    """
    Função principal para buscar e exportar informações de localização dos clientes da Auvo para CSV.
    """
    # 1. Inicialização e Autenticação
    client = AuvoAPIClient(API_KEY, API_TOKEN)

    if not client.authenticate():
        print("❌ Não foi possível conectar e autenticar na API do Auvo. Verifique suas credenciais.")
        return

    print("✅ Autenticação bem-sucedida.")

    # 2. Buscar todos os clientes
    print("\nBuscando lista de clientes...")
    customers = client.get_customers(active=True)
    
    if not customers:
        print("❌ Nenhum cliente encontrado.")
        return

    # 3. Buscar informações detalhadas de cada cliente
    print(f"\nBuscando informações detalhadas de {len(customers)} clientes...")
    clientes_localizacao = []
    
    for idx, customer in enumerate(customers, 1):
        customer_id = customer.get("id")
        
        if customer_id:
            print(f"  [{idx}/{len(customers)}] Buscando dados do cliente ID {customer_id}...")
            
            customer_detail = client.get_customer_by_id(customer_id)
            
            if customer_detail:
                # Extrair apenas os campos necessários
                clientes_localizacao.append({
                    "ID_CLIENTE": customer_detail.get("id"),
                    "NOME_CLIENTE": customer_detail.get("description", "N/A"),
                    "LATITUDE": customer_detail.get("latitude", "N/A"),
                    "LONGITUDE": customer_detail.get("longitude", "N/A"),
                    "COMPLEMENTO_ENDERECO": customer_detail.get("adressComplement", "N/A"),
                    "ENDERECO": customer_detail.get("address", "N/A")
                })
    
    print(f"\n✅ Total de {len(clientes_localizacao)} clientes com dados de localização coletados.")

    # 4. Salvar em Arquivo CSV
    base_dir = os.path.dirname(__file__)
    csv_dir = os.path.join(base_dir, "csv")
    os.makedirs(csv_dir, exist_ok=True) 

    filename = "clientes_localizacao.csv"
    csv_path = os.path.join(csv_dir, filename)

    save_to_csv(clientes_localizacao, csv_path)
    print(f"✅ Arquivo CSV salvo com sucesso em '{csv_path}'")

    # 5. Criar CSV com equipamentos linkados aos clientes (com localização)
    print("\n" + "="*60)
    print("Gerando CSV de equipamentos com localização dos clientes...")
    print("="*60)
    
    # 5.1. Ler CSV de equipamentos
    equipments_csv_path = os.path.join(csv_dir, "inventario_equipamentos_filtrados_conectividade_chip.csv")
    
    if not os.path.exists(equipments_csv_path):
        print(f"❌ Arquivo de equipamentos não encontrado: {equipments_csv_path}")
        print("Execute o script auvo_equipments.py primeiro para gerar o arquivo de equipamentos.")
        return
    
    equipamentos_com_localizacao = []
    
    print(f"\nLendo equipamentos de: {equipments_csv_path}")
    with open(equipments_csv_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile, delimiter=';')
        equipments_data = list(reader)
    
    print(f"✅ {len(equipments_data)} equipamentos lidos do CSV.")
    
    # 5.2. Criar dicionário de clientes para busca rápida
    clientes_dict = {str(c["ID_CLIENTE"]): c for c in clientes_localizacao}
    
    # 5.3. Linkar equipamentos aos clientes e adicionar localização
    equipamentos_sem_cliente = 0
    equipamentos_linkados = 0
    
    for eq in equipments_data:
        id_cliente = eq.get("ID_CLIENTE_OU_STATUS", "").strip()
        
        # Ignorar equipamentos sem associação ou com ID 0
        if not id_cliente or id_cliente == "0" or id_cliente == "SEM ASSOCIAÇÃO":
            equipamentos_sem_cliente += 1
            continue
        
        # Buscar cliente no dicionário
        cliente = clientes_dict.get(id_cliente)
        
        if cliente:
            equipamentos_com_localizacao.append({
                "ID_EQUIPAMENTO": eq.get("ID_AUVO"),
                "NOME_EQUIPAMENTO": eq.get("NOME_EQUIPAMENTO"),
                "IDENTIFICADOR_UNICO": eq.get("IDENTIFICADOR_UNICO"),
                "ID_CLIENTE": id_cliente,
                "NOME_CLIENTE": cliente.get("NOME_CLIENTE"),
                "LATITUDE": cliente.get("LATITUDE"),
                "LONGITUDE": cliente.get("LONGITUDE")
            })
            equipamentos_linkados += 1
        else:
            equipamentos_sem_cliente += 1
    
    print(f"\n✅ {equipamentos_linkados} equipamentos linkados a clientes com sucesso.")
    print(f"ℹ️  {equipamentos_sem_cliente} equipamentos sem cliente ou cliente não encontrado.")
    
    # 5.4. Salvar CSV de equipamentos com localização
    filename_equipments_location = "equipamentos_com_localizacao.csv"
    csv_path_equipments = os.path.join(csv_dir, filename_equipments_location)
    
    save_to_csv(equipamentos_com_localizacao, csv_path_equipments)
    print(f"✅ Arquivo CSV de equipamentos com localização salvo em '{csv_path_equipments}'")


if __name__ == "__main__":
    try:
        import requests 
    except ImportError:
        print("A biblioteca 'requests' não está instalada. Execute: pip install requests")
        sys.exit(1)
        
    main()
