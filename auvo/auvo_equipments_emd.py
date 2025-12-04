"""
auvo_equipments_emd.py
Script completo para buscar, filtrar e exportar equipamentos EMD da API Auvo para CSV.

Requisitos: requests, pandas, python-dotenv
pip install requests pandas python-dotenv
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
NOME_CATEGORIA_FOCADA = "EMD"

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
            for row in data_list:
                writer.writerow(row)
        print(f"✅ Arquivo CSV salvo com sucesso: {filename}")
        return True
    except Exception as e:
        print(f"❌ Erro ao salvar CSV: {e}")
        return False


class AuvoAPIClient:
    """
    Cliente para interagir com a API do Auvo.
    """

    def __init__(self, api_key, api_token):
        self.base_url = "https://api.auvo.com.br/v2"
        self.api_key = api_key
        self.api_token = api_token
        self.access_token = None
        self.token_expiration = None
        self.headers = {"Content-Type": "application/json"}

    def authenticate(self):
        """
        Faz login na API do Auvo e obtém o access_token.
        """
        url = f"{self.base_url}/login/"
        payload = {"apiKey": self.api_key, "apiToken": self.api_token}

        try:
            response = requests.post(url, json=payload, timeout=30)
            if response.status_code == 200:
                data = response.json()
                self.access_token = data.get("accessToken")
                expiration_str = data.get("expiration")
                
                if expiration_str:
                    self.token_expiration = datetime.fromisoformat(expiration_str.replace('Z', '+00:00'))
                
                self.headers["Authorization"] = f"Bearer {self.access_token}"
                print(f"✅ Autenticação bem-sucedida! Token expira em: {self.token_expiration}")
                return True
            else:
                print(f"❌ Erro na autenticação: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            print(f"❌ Erro ao autenticar: {e}")
            return False

    def ensure_authenticated(self):
        """
        Verifica se o token ainda é válido. Caso contrário, renova.
        """
        if not self.access_token or not self.token_expiration:
            return self.authenticate()
        
        now = datetime.now(self.token_expiration.tzinfo)
        if now >= (self.token_expiration - timedelta(minutes=5)):
            print("⚠️ Token próximo de expirar. Renovando...")
            return self.authenticate()
        
        return True

    def get_equipment_categories(self):
        """
        Lista todas as categorias de equipamentos.
        """
        if not self.ensure_authenticated():
            return []

        url = f"{self.base_url}/equipmentcategories/"
        
        try:
            response = requests.get(url, headers=self.headers, timeout=30)
            if response.status_code == 200:
                data = response.json()
                categories = data.get("data", [])
                print(f"✅ {len(categories)} categorias encontradas.")
                return categories
            else:
                print(f"❌ Erro ao buscar categorias: {response.status_code} - {response.text}")
                return []
        except Exception as e:
            print(f"❌ Erro ao buscar categorias: {e}")
            return []

    def get_equipment_category_id_by_name(self, category_name):
        """
        Busca o ID de uma categoria pelo nome.
        """
        categories = self.get_equipment_categories()
        
        for cat in categories:
            if cat.get("name", "").strip().upper() == category_name.strip().upper():
                cat_id = cat.get("id")
                print(f"✅ Categoria '{category_name}' encontrada com ID: {cat_id}")
                return cat_id
        
        print(f"⚠️ Categoria '{category_name}' não encontrada.")
        return None

    def get_equipments(self, category_id=None, name_filter="", page_size=100):
        """
        Busca equipamentos, opcionalmente filtrando por categoria e/ou nome.
        """
        if not self.ensure_authenticated():
            return []

        all_equipments = []
        page = 1
        has_more = True

        while has_more:
            param_filter = {
                "page": page,
                "pageSize": page_size
            }

            if category_id:
                param_filter["categoryId"] = category_id

            if name_filter:
                param_filter["name"] = name_filter

            url = f"{self.base_url}/equipments/"
            payload = {"paramFilter": json.dumps(param_filter)}

            try:
                response = requests.post(url, json=payload, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    equipments = data.get("data", [])
                    
                    if equipments:
                        all_equipments.extend(equipments)
                        print(f"📄 Página {page}: {len(equipments)} equipamentos obtidos (total: {len(all_equipments)})")
                        page += 1
                    else:
                        has_more = False
                else:
                    print(f"❌ Erro ao buscar equipamentos (página {page}): {response.status_code} - {response.text}")
                    has_more = False
            except Exception as e:
                print(f"❌ Erro ao buscar equipamentos (página {page}): {e}")
                has_more = False

        print(f"✅ Total de equipamentos obtidos: {len(all_equipments)}")
        return all_equipments


def normalize_equipment_data(equipment):
    """
    Extrai e normaliza os dados relevantes de um equipamento.
    """
    equip_id = equipment.get("id")
    name = equipment.get("name", "")
    description = equipment.get("description", "")
    brand = equipment.get("brand", "")
    model = equipment.get("model", "")
    serial_number = equipment.get("serialNumber", "")
    identifier = equipment.get("identifier", "")
    
    # Cliente associado
    customer = equipment.get("customer") or {}
    customer_id = customer.get("id", "")
    customer_name = customer.get("name", "")
    
    # Categoria
    category = equipment.get("category") or {}
    category_id = category.get("id", "")
    category_name = category.get("name", "")
    
    # Status
    active = equipment.get("active", False)
    
    # Datas
    created_at = equipment.get("createdAt", "")
    updated_at = equipment.get("updatedAt", "")
    
    return {
        "id": equip_id,
        "name": name,
        "description": description,
        "brand": brand,
        "model": model,
        "serialNumber": serial_number,
        "identifier": identifier,
        "customerId": customer_id,
        "customerName": customer_name,
        "categoryId": category_id,
        "categoryName": category_name,
        "active": active,
        "createdAt": created_at,
        "updatedAt": updated_at
    }


def main():
    print("=" * 80)
    print("EXPORTAÇÃO DE EQUIPAMENTOS EMD - AUVO API")
    print("=" * 80)
    print()

    # Criar pasta csv se não existir
    os.makedirs("csv", exist_ok=True)

    # Inicializar cliente
    client = AuvoAPIClient(API_KEY, API_TOKEN)

    # Autenticar
    if not client.authenticate():
        print("❌ Falha na autenticação. Verifique suas credenciais.")
        return

    # Buscar ID da categoria
    category_id = client.get_equipment_category_id_by_name(NOME_CATEGORIA_FOCADA)
    
    if not category_id:
        print(f"❌ Não foi possível encontrar a categoria '{NOME_CATEGORIA_FOCADA}'.")
        return

    # Buscar equipamentos
    print()
    print(f"🔍 Buscando equipamentos da categoria '{NOME_CATEGORIA_FOCADA}'...")
    if TERMO_CHAVE_NOME:
        print(f"   Filtro de nome: '{TERMO_CHAVE_NOME}'")
    print()

    equipments = client.get_equipments(
        category_id=category_id,
        name_filter=TERMO_CHAVE_NOME
    )

    if not equipments:
        print("⚠️ Nenhum equipamento encontrado com os critérios especificados.")
        return

    # Normalizar dados
    print()
    print("📊 Normalizando dados...")
    normalized_data = [normalize_equipment_data(eq) for eq in equipments]

    # Salvar CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"csv/inventario_equipamentos_EMD_{timestamp}.csv"
    
    print()
    if save_to_csv(normalized_data, filename):
        print()
        print("=" * 80)
        print(f"✅ Exportação concluída com sucesso!")
        print(f"   📁 Arquivo: {filename}")
        print(f"   📊 Total de equipamentos: {len(normalized_data)}")
        print("=" * 80)
    else:
        print("❌ Falha ao salvar o arquivo CSV.")


if __name__ == "__main__":
    main()
