"""
comparar_rcds_auvo_admin.py
Script para gerar CSV comparativo entre RCDs do Auvo e do Painel Admin

Gera CSV com:
- MAC do RCD
- Cliente no Auvo (ID e nome)
- Cliente no Admin (ID e nome)
- Status de correspondência
"""

import os
import sys
import requests
import pandas as pd
from datetime import datetime, timedelta
import re
import json
import math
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

    def get_customers(self, active=None, page_size=100):
        """
        Busca todos os clientes registrados na Auvo (ativos e/ou inativos).
        
        Args:
            active: None (todos), True (só ativos), False (só inativos)
        
        Returns:
            Lista de clientes
        """
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        all_customers = []
        current_page = 1
        
        # Criar o filtro como JSON string
        if active is not None:
            filter_payload = {"active": active}
            param_filter_json = json.dumps(filter_payload)
        else:
            param_filter_json = json.dumps({})

        while True:
            params = {
                "paramFilter": param_filter_json,
                "page": current_page,
                "pageSize": page_size,
                "order": "asc",
                "selectfields": ""
            }

            try:
                response = requests.get(
                    f"{self.base_url}/customers/",
                    headers=self.headers,
                    params=params,
                    timeout=30
                )
                response.raise_for_status()
                data = response.json()
                
                if not data.get("result", {}).get("entityList"):
                    break

                all_customers.extend(data["result"]["entityList"])

                paging_data = data["result"].get("pagedSearchReturnData", {})
                total_items = paging_data.get("totalItems", 0)
                page_size_used = paging_data.get("pageSize", page_size)
                
                total_pages = math.ceil(total_items / page_size_used) if page_size_used else 1
                
                if current_page >= total_pages:
                    break

                current_page += 1

            except requests.exceptions.RequestException as e:
                print(f"Erro ao buscar clientes (página {current_page}): {e}")
                break

        return all_customers

    def get_equipments(self, page_size=100):
        """
        Busca todos os equipamentos (RCDs) cadastrados no Auvo.
        
        Returns:
            Lista de equipamentos
        """
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        all_equipments = []
        current_page = 1
        
        # Filtrar apenas RCDs
        filter_payload = {}
        param_filter_json = json.dumps(filter_payload)

        while True:
            params = {
                "paramFilter": param_filter_json,
                "page": current_page,
                "pageSize": page_size,
                "order": "asc"
            }

            try:
                response = requests.get(
                    f"{self.base_url}/equipments/",
                    headers=self.headers,
                    params=params,
                    timeout=30
                )
                response.raise_for_status()
                data = response.json()
                
                if not data.get("result", {}).get("entityList"):
                    break

                all_equipments.extend(data["result"]["entityList"])

                paging_data = data["result"].get("pagedSearchReturnData", {})
                total_items = paging_data.get("totalItems", 0)
                page_size_used = paging_data.get("pageSize", page_size)
                
                total_pages = math.ceil(total_items / page_size_used) if page_size_used else 1
                
                if current_page >= total_pages:
                    break

                current_page += 1

            except requests.exceptions.RequestException as e:
                print(f"Erro ao buscar equipamentos (página {current_page}): {e}")
                break

        return all_equipments


def normalize_mac(mac):
    """Normaliza endereço MAC para uppercase sem separadores."""
    if pd.isna(mac):
        return None
    mac_str = str(mac).strip().upper()
    mac_str = mac_str.replace(':', '').replace('-', '').replace('.', '')
    return mac_str if mac_str else None


def main():
    """
    Função principal para comparar RCDs do Auvo com o Painel Admin.
    """
    print("="*80)
    print("COMPARAÇÃO: RCDs AUVO vs PAINEL ADMIN")
    print("="*80)
    
    # Definir caminhos dos arquivos
    base_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(base_dir)
    
    admin_instalacoes_csv = os.path.join(parent_dir, "painel_admin", 
                                         "instalacoes_left_joint_estabelecimentos_202511271047_202511280953.csv")
    
    # 1. Ler dados do Admin
    print("\n📖 Lendo dados do Painel Admin...")
    try:
        df_instalacoes = pd.read_csv(admin_instalacoes_csv, dtype=str)
        print(f"  ✅ Admin Instalações: {len(df_instalacoes)} registros")
    except Exception as e:
        print(f"❌ Erro ao ler arquivo do Admin: {e}")
        return
    
    # Normalizar MACs do Admin
    df_instalacoes['mac_normalized'] = df_instalacoes['mac'].apply(normalize_mac)
    
    # Criar mapa do Admin: MAC -> dados
    admin_map = {}
    for _, row in df_instalacoes.iterrows():
        mac = row['mac_normalized']
        if mac:
            admin_map[mac] = {
                'id_cliente_admin': row.get('id_cliente', ''),
                'cliente_admin': row.get('cliente', ''),
                'nome_fantasia_admin': row.get('nome_fantasia', ''),
                'cnpj_admin': row.get('cnpj', '')
            }
    
    print(f"  ✅ {len(admin_map)} RCDs únicos no Admin")
    
    # 2. Autenticar no Auvo
    print("\n🔐 Autenticando na API do Auvo...")
    client = AuvoAPIClient(API_KEY, API_TOKEN)
    
    if not client.authenticate():
        print("❌ Não foi possível autenticar na API do Auvo.")
        return
    
    print("✅ Autenticação bem-sucedida.")
    
    # 3. Buscar clientes do Auvo (ativos e inativos)
    print("\n📋 Buscando clientes do Auvo...")
    clientes_auvo = client.get_customers(active=None)  # Todos
    print(f"✅ {len(clientes_auvo)} clientes encontrados no Auvo.")
    
    # Criar mapa de clientes: ID -> dados
    clientes_map = {}
    for cliente in clientes_auvo:
        cliente_id = str(cliente.get('id'))
        clientes_map[cliente_id] = {
            'nome': cliente.get('description') or cliente.get('name', ''),
            'cnpj': cliente.get('cpfCnpj', ''),
            'ativo': cliente.get('active', True)
        }
    
    # 4. Buscar equipamentos (RCDs) do Auvo
    print("\n📋 Buscando RCDs do Auvo...")
    equipamentos = client.get_equipments()
    print(f"✅ {len(equipamentos)} equipamentos encontrados no Auvo.")
    
    # 5. Processar e comparar
    print("\n🔄 Processando comparação...")
    
    # Debug: Mostrar primeiros MACs do Auvo
    print("\n🔍 DEBUG: Primeiros 5 equipamentos do Auvo:")
    for i, equip in enumerate(equipamentos[:5]):
        identifier = equip.get('identifier', '')
        desc = equip.get('description', '')
        print(f"  {i+1}. identifier: '{identifier}' | description: '{desc}'")
    
    comparacao = []
    
    # Todos os MACs únicos (união de Auvo e Admin)
    macs_auvo = set()
    auvo_map = {}
    
    for equip in equipamentos:
        # Buscar MAC no campo identifier
        mac_raw = equip.get('identifier', '')
        mac_normalized = normalize_mac(mac_raw)
        
        if mac_normalized:
            macs_auvo.add(mac_normalized)
            
            cliente_id = equip.get('associatedCustomerId')
            cliente_info = clientes_map.get(str(cliente_id), {}) if cliente_id else {}
            
            auvo_map[mac_normalized] = {
                'id_auvo': equip.get('id', ''),
                'nome_auvo': equip.get('description', ''),
                'cliente_id_auvo': cliente_id if cliente_id else '',
                'cliente_nome_auvo': cliente_info.get('nome', ''),
                'cliente_ativo_auvo': cliente_info.get('ativo', ''),
                'cliente_cnpj_auvo': cliente_info.get('cnpj', '')
            }
    
    todos_macs = macs_auvo.union(set(admin_map.keys()))
    print(f"  ✅ {len(todos_macs)} MACs únicos no total")
    
    # Comparar cada MAC
    for mac in sorted(todos_macs):
        admin_info = admin_map.get(mac, {})
        auvo_info = auvo_map.get(mac, {})
        
        # Determinar status
        tem_no_admin = mac in admin_map
        tem_no_auvo = mac in auvo_map
        tem_cliente_admin = bool(admin_info.get('cliente_admin') or admin_info.get('nome_fantasia_admin'))
        tem_cliente_auvo = bool(auvo_info.get('cliente_id_auvo'))
        
        if not tem_no_auvo:
            status = "Só no Admin"
        elif not tem_no_admin:
            status = "Só no Auvo"
        elif not tem_cliente_auvo and not tem_cliente_admin:
            status = "Sem cliente (ambos)"
        elif not tem_cliente_auvo:
            status = "Sem cliente no Auvo"
        elif not tem_cliente_admin:
            status = "Sem cliente no Admin"
        else:
            status = "OK - Com cliente"
        
        comparacao.append({
            'MAC': mac,
            'ID_Cliente_Admin': admin_info.get('id_cliente_admin', ''),
            'Cliente_Admin': admin_info.get('cliente_admin', ''),
            'Nome_Fantasia_Admin': admin_info.get('nome_fantasia_admin', ''),
            'Associacao_Auvo': auvo_info.get('cliente_nome_auvo', 'SEM CLIENTE')
        })
    
    # 6. Salvar em CSV
    csv_dir = os.path.join(base_dir, "csv")
    os.makedirs(csv_dir, exist_ok=True)
    
    output_file = os.path.join(csv_dir, "comparacao_rcds_auvo_admin.csv")
    
    df_comparacao = pd.DataFrame(comparacao)
    df_comparacao.to_csv(output_file, sep=';', index=False, encoding='utf-8')
    
    print(f"\n✅ Comparação salva em: {output_file}")
    
    # 7. Estatísticas
    print("\n📊 ESTATÍSTICAS:")
    print("="*80)
    print(f"Total de RCDs únicos: {len(comparacao)}")
    
    # Contar por tipo
    sem_cliente_auvo = len([r for r in comparacao if not r['Associacao_Auvo'] or r['Associacao_Auvo'] == 'SEM CLIENTE'])
    sem_info_admin = len([r for r in comparacao if not r['Cliente_Admin'] and not r['Nome_Fantasia_Admin']])
    com_ambos = len([r for r in comparacao if r['Associacao_Auvo'] and r['Associacao_Auvo'] != 'SEM CLIENTE' and (r['Cliente_Admin'] or r['Nome_Fantasia_Admin'])])
    
    print(f"RCDs sem cliente no Auvo: {sem_cliente_auvo}")
    print(f"RCDs sem informação no Admin: {sem_info_admin}")
    print(f"RCDs com cliente em ambos: {com_ambos}")
    
    print("\n✅ Processo concluído!")
    print("="*80)


if __name__ == "__main__":
    main()
