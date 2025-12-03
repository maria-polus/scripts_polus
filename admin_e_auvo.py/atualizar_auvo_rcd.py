# -*- coding: utf-8 -*-
"""
atualizar_auvo_rcd.py
Script para atualizar os dados de RCD no Auvo baseado nas informações do Painel Admin.

Atualiza:
1. Nome do equipamento para "RCD"
2. Cliente associado conforme painel admin
3. Remove cliente se não houver instalação no admin

Requisitos: requests, pandas
pip install requests pandas
"""

import os
import sys
import os
import sys
import csv
import requests
import pandas as pd
from datetime import datetime, timedelta
import time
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

    def get_customers(self, active=True, page_size=100):
        """
        Busca todos os clientes registrados na Auvo.
        
        Returns:
            Lista de clientes
        """
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        all_customers = []
        current_page = 1
        
        import json
        import math
        
        # Criar o filtro como JSON string
        filter_payload = {"active": active}
        param_filter_json = json.dumps(filter_payload)

        while True:
            params = {
                "paramFilter": param_filter_json,
                "page": current_page,
                "pageSize": page_size,
                "order": "asc",
                "selectfields": ""  # Todos os campos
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
                
            except Exception as e:
                print(f"❌ Erro ao buscar clientes página {current_page}: {str(e)}")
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
        
        import json
        import math
        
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

    def create_customer(self, name, cpf_cnpj=None, address=None, latitude=None, longitude=None):
        """
        Cria um novo cliente no Auvo.
        
        Args:
            name: Nome do cliente (obrigatório)
            cpf_cnpj: CPF/CNPJ do cliente (opcional)
            address: Endereço do cliente (opcional)
            latitude: Latitude do endereço (opcional)
            longitude: Longitude do endereço (opcional)
        
        Returns:
            ID do cliente criado ou None em caso de erro
        """
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        import math
        
        # Função auxiliar para verificar se valor é válido (não é None, NaN ou infinito)
        def is_valid_value(val):
            if val is None:
                return False
            if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
                return False
            if isinstance(val, str) and val.lower() == 'nan':
                return False
            return True

        payload = {
            "name": name,
            "active": True
        }
        
        # Adicionar campos opcionais apenas se válidos
        if cpf_cnpj and is_valid_value(cpf_cnpj):
            payload["cpfCnpj"] = cpf_cnpj
        if address and is_valid_value(address):
            payload["address"] = address
        if latitude is not None and is_valid_value(latitude):
            payload["latitude"] = str(latitude)
        if longitude is not None and is_valid_value(longitude):
            payload["longitude"] = str(longitude)

        try:
            response = requests.post(
                f"{self.base_url}/customers/",
                headers=self.headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            result = response.json().get("result", {})
            customer_id = result.get("id")
            print(f"  ✅ Cliente '{name}' criado com ID: {customer_id}")
            return customer_id

        except requests.exceptions.HTTPError as e:
            print(f"  ❌ Erro ao criar cliente '{name}': {e.response.status_code} - {e.response.text}")
            return None
        except Exception as e:
            print(f"  ❌ Erro inesperado ao criar cliente '{name}': {str(e)}")
            return None

    def update_equipment(self, equipment_id, updates):
        """
        Atualiza um equipamento usando PATCH.
        
        Args:
            equipment_id: ID do equipamento no Auvo
            updates: Lista de operações no formato JSON Patch
                     Ex: [{"op": "replace", "path": "name", "value": "RCD"}]
        
        Returns:
            True se sucesso, False caso contrário
        """
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        try:
            response = requests.patch(
                f"{self.base_url}/equipments/{equipment_id}",
                headers=self.headers,
                json=updates,
                timeout=30
            )
            response.raise_for_status()
            return True

        except requests.exceptions.HTTPError as e:
            print(f"❌ Erro ao atualizar equipamento {equipment_id}: {e.response.status_code} - {e.response.text}")
            return False
        except Exception as e:
            print(f"❌ Erro inesperado ao atualizar equipamento {equipment_id}: {str(e)}")
            return False


def normalize_mac(mac):
    """Normaliza o endereço MAC para formato padronizado."""
    if pd.isna(mac):
        return None
    mac_str = str(mac).strip().strip('"').upper()
    return mac_str if mac_str else None


def normalize_id(id_val):
    """Normaliza IDs para string, tratando casos especiais."""
    if pd.isna(id_val):
        return None
    id_str = str(id_val).strip()
    if id_str in ['0', 'SEM ASSOCIAÇÃO', '']:
        return None
    return id_str


def normalize_cliente_name(name):
    """Normaliza nome de cliente para comparação."""
    if pd.isna(name):
        return None
    name_str = str(name).strip().upper()
    return name_str if name_str else None


def normalize_cpf_cnpj(cpf_cnpj):
    """Normaliza CPF/CNPJ removendo caracteres especiais."""
    if pd.isna(cpf_cnpj):
        return None
    # Remove pontos, traços, barras e espaços
    cpf_cnpj_str = str(cpf_cnpj).strip()
    cpf_cnpj_str = cpf_cnpj_str.replace('.', '').replace('-', '').replace('/', '').replace(' ', '')
    return cpf_cnpj_str if cpf_cnpj_str else None


def main():
    """
    Função principal para atualizar RCDs no Auvo baseado no Painel Admin.
    """
    print("="*80)
    print("ATUALIZAÇÃO DE RCDs NO AUVO - BASEADO NO PAINEL ADMIN")
    print("="*80)
    
    # 1. Definir caminhos dos arquivos
    base_dir = os.path.dirname(__file__)
    parent_dir = os.path.dirname(base_dir)
    
    admin_instalacoes_csv = os.path.join(parent_dir, "painel_admin", "instalacoes_left_joint_estabelecimentos_202511271047_202511280953.csv")
    admin_dispositivos_csv = os.path.join(parent_dir, "painel_admin", "dispositivos_202511271049.csv")
    
    # 2. Verificar existência dos arquivos
    print("\n📂 Verificando arquivos necessários...")
    
    if not os.path.exists(admin_instalacoes_csv):
        print(f"❌ Arquivo de instalações do Admin não encontrado: {admin_instalacoes_csv}")
        return
    
    if not os.path.exists(admin_dispositivos_csv):
        print(f"❌ Arquivo de dispositivos do Admin não encontrado: {admin_dispositivos_csv}")
        return
    
    print("✅ Todos os arquivos encontrados.")
    
    # 3. Ler arquivos CSV
    print("\n📖 Lendo dados dos CSVs do Admin...")
    
    try:
        df_instalacoes = pd.read_csv(admin_instalacoes_csv, dtype=str)
        df_dispositivos = pd.read_csv(admin_dispositivos_csv, dtype=str)
        
        print(f"  ✅ Admin Instalações: {len(df_instalacoes)} registros")
        print(f"  ✅ Admin Dispositivos: {len(df_dispositivos)} registros")
        
    except Exception as e:
        print(f"❌ Erro ao ler os arquivos CSV: {e}")
        return
    
    # 4. Normalizar MACs e CPF/CNPJ
    print("\n🔄 Normalizando endereços MAC e CPF/CNPJ...")
    df_instalacoes['mac_normalized'] = df_instalacoes['mac'].apply(normalize_mac)
    df_instalacoes['cpfcnpj_normalized'] = df_instalacoes['cnpj'].apply(normalize_cpf_cnpj)
    df_dispositivos['mac_normalized'] = df_dispositivos['mac'].apply(normalize_mac)
    
    # 5. Criar dicionários
    admin_instalacoes_map = {}
    for _, row in df_instalacoes.iterrows():
        mac = row['mac_normalized']
        if mac:
            admin_instalacoes_map[mac] = {
                'id_cliente': normalize_id(row.get('id_cliente')),
                'nome_cliente': row.get('cliente', 'N/A'),
                'nome_fantasia': row.get('nome_fantasia', ''),
                'cnpj': row.get('cnpj'),
                'cpfcnpj_normalized': row.get('cpfcnpj_normalized'),
                'endereco': row.get('rua'),
                'latitude': row.get('latitude'),
                'longitude': row.get('longitude')
            }
    
    admin_dispositivos_macs = set(df_dispositivos['mac_normalized'].dropna())
    
    print(f"  ✅ {len(admin_instalacoes_map)} RCDs com instalação no Admin")
    print(f"  ✅ {len(admin_dispositivos_macs)} RCDs cadastrados no Admin")
    
    # 6. Autenticar na API do Auvo
    print("\n🔐 Autenticando na API do Auvo...")
    client = AuvoAPIClient(API_KEY, API_TOKEN)
    
    if not client.authenticate():
        print("❌ Não foi possível autenticar na API do Auvo. Verifique suas credenciais.")
        return
    
    print("✅ Autenticação bem-sucedida.")
    
    # 7. Buscar clientes do Auvo (ativos E inativos)
    print("\n📋 Buscando clientes ATIVOS do Auvo...")
    clientes_ativos = client.get_customers(active=True)
    print(f"✅ {len(clientes_ativos)} clientes ativos encontrados.")
    
    print("\n📋 Buscando clientes INATIVOS do Auvo...")
    clientes_inativos = client.get_customers(active=False)
    print(f"✅ {len(clientes_inativos)} clientes inativos encontrados.")
    
    # Combinar todos os clientes
    clientes_auvo = clientes_ativos + clientes_inativos
    print(f"\n📊 TOTAL: {len(clientes_auvo)} clientes (ativos + inativos).")
    
    # Criar mapa de CPF/CNPJ -> lista de clientes no Auvo
    auvo_clientes_por_cpfcnpj = {}
    auvo_clientes_por_nome = {}
    
    for cliente in clientes_auvo:
        cpf_cnpj = normalize_cpf_cnpj(cliente.get('cpfCnpj'))
        nome = normalize_cliente_name(cliente.get('description') or cliente.get('name'))
        
        cliente_info = {
            'id': cliente.get('id'),
            'name': cliente.get('description') or cliente.get('name'),
            'cpfCnpj': cliente.get('cpfCnpj'),
            'address': cliente.get('address', ''),
            'active': cliente.get('active', True)
        }
        
        # Mapear por CNPJ
        if cpf_cnpj:
            if cpf_cnpj not in auvo_clientes_por_cpfcnpj:
                auvo_clientes_por_cpfcnpj[cpf_cnpj] = []
            auvo_clientes_por_cpfcnpj[cpf_cnpj].append(cliente_info)
        
        # Mapear por nome
        if nome:
            if nome not in auvo_clientes_por_nome:
                auvo_clientes_por_nome[nome] = []
            auvo_clientes_por_nome[nome].append(cliente_info)
    
    print(f"✅ {len(auvo_clientes_por_cpfcnpj)} CPF/CNPJ únicos de clientes mapeados.")
    print(f"✅ {len(auvo_clientes_por_nome)} nomes únicos de clientes mapeados.")
    
    # Debug: Verificar alguns CNPJs específicos para diagnóstico
    cnpjs_debug = ["11832478000285", "51266843000175"]  # Dona de Casa e Rams Prime Beef
    for cnpj_test in cnpjs_debug:
        if cnpj_test in auvo_clientes_por_cpfcnpj:
            clientes = auvo_clientes_por_cpfcnpj[cnpj_test]
            print(f"  🔍 DEBUG: CNPJ {cnpj_test} encontrado no Auvo:")
            for c in clientes:
                print(f"      - {c['name']} (ID: {c['id']})")
        else:
            print(f"  ⚠️  DEBUG: CNPJ {cnpj_test} NÃO encontrado no mapa do Auvo")
    
    # 8. Buscar RCDs do Auvo diretamente da API
    print("\n📋 Buscando RCDs do Auvo via API...")
    equipments_auvo = client.get_equipments()
    print(f"✅ {len(equipments_auvo)} RCDs encontrados no Auvo.")
    
    # Criar estrutura similar ao df_auvo para manter compatibilidade
    auvo_rcds = []
    for equip in equipments_auvo:
        mac_raw = equip.get('identifier', '')
        mac_normalized = normalize_mac(mac_raw)
        if mac_normalized:
            # Usar associatedCustomerId que é o campo correto no Auvo
            customer_id = equip.get('associatedCustomerId')
            # Converter 0 para None (SEM CLIENTE)
            if customer_id == 0:
                customer_id = None
            
            auvo_rcds.append({
                'mac_normalized': mac_normalized,
                'ID_AUVO': equip.get('id'),
                'ID_CLIENTE': customer_id
            })
    
    print(f"✅ {len(auvo_rcds)} RCDs com MAC válido.")
    
    # 9. Processar atualizações
    print("\n🔄 Iniciando atualizações no Auvo...")
    print("="*80)
    
    atualizacoes_sucesso = []
    atualizacoes_falha = []
    sem_necessidade = []
    contador = 0  # Contador para o limite de teste
    
    # Carregar RCDs já processados (se existir log)
    csv_dir = os.path.join(base_dir, "csv")
    log_sucesso_path = os.path.join(csv_dir, "atualizacoes_sucesso.csv")
    processados_macs = set()
    
    if os.path.exists(log_sucesso_path):
        try:
            df_processados = pd.read_csv(log_sucesso_path, sep=';', dtype=str)
            processados_macs = set(df_processados['MAC'].dropna())
            if processados_macs:
                print(f"📋 {len(processados_macs)} RCDs já processados anteriormente (serão pulados).\n")
        except Exception as e:
            print(f"⚠️  Não foi possível ler log anterior: {e}\n")
    
    for idx, rcd in enumerate(auvo_rcds):
        mac = rcd['mac_normalized']
        id_auvo = rcd['ID_AUVO']
        id_cliente_auvo_atual = normalize_id(rcd['ID_CLIENTE'])
        
        if not mac:
            continue
        
        # Pular RCDs já processados anteriormente
        if mac in processados_macs:
            continue
        
        # Determinar qual deve ser o cliente correto
        admin_data = admin_instalacoes_map.get(mac)
        
        if admin_data:
            # RCD tem instalação no Admin
            nome_cliente_raw = admin_data['nome_cliente']
            # Validar nome_cliente para evitar nan
            if pd.isna(nome_cliente_raw) or not nome_cliente_raw or str(nome_cliente_raw).lower() == 'nan':
                # RCD tem instalação mas sem cliente definido - deve ficar SEM CLIENTE no Auvo
                if id_cliente_auvo_atual:
                    # Tem cliente no Auvo mas não deveria ter - remover associação
                    print(f"\n[{idx + 1}/{len(auvo_rcds)}] RCD {mac} (ID: {id_auvo})")
                    print(f"  ⚠️  Admin: instalação SEM CLIENTE definido")
                    print(f"  🔄 Auvo: tem cliente associado (removendo...)")
                    
                    # Atualizar para remover cliente usando JSON Patch
                    updates = [{
                        "op": "replace",
                        "path": "associatedCustomerId",
                        "value": 0
                    }]
                    sucesso = client.update_equipment(id_auvo, updates)
                    if sucesso:
                        print(f"  ✅ Cliente removido com sucesso")
                        atualizacoes_sucesso.append({
                            'MAC': mac,
                            'ID_AUVO': id_auvo,
                            'ACAO': 'REMOVER_CLIENTE',
                            'CLIENTE_ANTES': id_cliente_auvo_atual,
                            'CLIENTE_DEPOIS': 'SEM_CLIENTE',
                            'METODO': 'instalacao_sem_cliente'
                        })
                    else:
                        print(f"  ❌ Falha na remoção")
                        atualizacoes_falha.append({
                            'MAC': mac,
                            'ID_AUVO': id_auvo,
                            'MOTIVO': 'Erro ao remover cliente'
                        })
                else:
                    # Já está sem cliente no Auvo - ok
                    pass
                continue
            nome_cliente_admin = str(nome_cliente_raw).strip()
            
            nome_fantasia_raw = admin_data.get('nome_fantasia', '')
            # Tratar nome_fantasia que pode ser NaN/float
            if pd.isna(nome_fantasia_raw) or not nome_fantasia_raw:
                nome_fantasia_admin = ''
            else:
                nome_fantasia_admin = str(nome_fantasia_raw).strip()
            cpf_cnpj_admin = admin_data['cpfcnpj_normalized']
            
            # PRIORIDADE 1: Buscar por nome fantasia (se existir)
            clientes_encontrados = []
            metodo_busca = ""
            
            if nome_fantasia_admin:
                nome_fantasia_normalizado = normalize_cliente_name(nome_fantasia_admin)
                clientes_encontrados = auvo_clientes_por_nome.get(nome_fantasia_normalizado, [])
                if clientes_encontrados:
                    metodo_busca = "nome fantasia"
            
            # PRIORIDADE 2: Se não encontrou por nome fantasia, buscar por nome cliente
            if not clientes_encontrados:
                nome_normalizado = normalize_cliente_name(nome_cliente_admin)
                clientes_encontrados = auvo_clientes_por_nome.get(nome_normalizado, [])
                if clientes_encontrados:
                    metodo_busca = "nome cliente"
            
            # PRIORIDADE 3: Se não encontrou por nome, buscar por CNPJ
            if not clientes_encontrados and cpf_cnpj_admin:
                clientes_encontrados = auvo_clientes_por_cpfcnpj.get(cpf_cnpj_admin, [])
                if clientes_encontrados:
                    metodo_busca = "CNPJ"
            
            # PRIORIDADE 4: Se ainda não encontrou, tentar busca parcial por nome (contém)
            if not clientes_encontrados:
                nome_busca = nome_fantasia_admin if nome_fantasia_admin else nome_cliente_admin
                nome_busca_normalizado = normalize_cliente_name(nome_busca)
                if nome_busca_normalizado and len(nome_busca_normalizado) > 5:
                    # Buscar clientes que contenham o nome ou vice-versa
                    for nome_auvo, clientes in auvo_clientes_por_nome.items():
                        # Verificar se um nome contém o outro
                        if (nome_busca_normalizado in nome_auvo or 
                            nome_auvo in nome_busca_normalizado):
                            clientes_encontrados = clientes
                            metodo_busca = f"nome parcial ('{nome_busca}' ↔ '{clientes[0]['name']}')"
                            break
            
            # ANTES de processar, verificar se CNPJ existe (mesmo que nome não tenha dado match)
            # Isso previne tentativas de criação de duplicatas
            if not clientes_encontrados and cpf_cnpj_admin:
                clientes_por_cnpj_verificacao = auvo_clientes_por_cpfcnpj.get(cpf_cnpj_admin, [])
                if clientes_por_cnpj_verificacao:
                    # CNPJ existe, usar esse cliente
                    clientes_encontrados = clientes_por_cnpj_verificacao
                    metodo_busca = "CNPJ (verificação)"
                    
                    nome_para_criar = nome_fantasia_admin if nome_fantasia_admin else nome_cliente_admin
                    print(f"⚠️  Cliente '{nome_para_criar}' tem CNPJ já cadastrado no Auvo para RCD {mac}")
                    print(f"  📌 Cliente(s) existente(s) com CNPJ {cpf_cnpj_admin}:")
                    for cliente in clientes_por_cnpj_verificacao:
                        print(f"    - {cliente['name']} (ID: {cliente['id']})")
            
            if clientes_encontrados:
                # Se houver múltiplos clientes, usar o primeiro ativo
                cliente_auvo_info = None
                for cliente in clientes_encontrados:
                    if cliente['active']:
                        cliente_auvo_info = cliente
                        break
                if not cliente_auvo_info:
                    cliente_auvo_info = clientes_encontrados[0]
                
                id_cliente_correto = str(cliente_auvo_info['id'])
                
                if len(clientes_encontrados) > 1:
                    print(f"⚠️  RCD {mac}: Múltiplos clientes encontrados por {metodo_busca}:")
                    for i, cliente in enumerate(clientes_encontrados, 1):
                        print(f"    {i}. ID {cliente['id']}: {cliente['name']} (CNPJ: {cliente['cpfCnpj']})")
                    print(f"  Usando: {cliente_auvo_info['name']} (ID: {id_cliente_correto})")
                
                situacao = f"Com cliente: {cliente_auvo_info['name']} (ID Auvo: {id_cliente_correto}) [Busca: {metodo_busca}]"
            else:
                # Cliente não encontrado - criar novo
                nome_para_criar = nome_fantasia_admin if nome_fantasia_admin else nome_cliente_admin
                
                # Verificação final redundante (já foi feita acima, mas mantém segurança)
                if cpf_cnpj_admin:
                    clientes_por_cnpj = auvo_clientes_por_cpfcnpj.get(cpf_cnpj_admin, [])
                else:
                    clientes_por_cnpj = []
                
                if clientes_por_cnpj:
                    # CNPJ existe mas nome é diferente - usar cliente existente
                    print(f"⚠️  Cliente '{nome_para_criar}' não encontrado no Auvo para RCD {mac}")
                    print(f"  ⚠️  Cliente com CNPJ {cpf_cnpj_admin} já existe no Auvo com nome diferente:")
                    for cliente in clientes_por_cnpj:
                        print(f"    - {cliente['name']} (ID: {cliente['id']})")
                    
                    # Usar o primeiro cliente ativo encontrado
                    cliente_existente = None
                    for cliente in clientes_por_cnpj:
                        if cliente['active']:
                            cliente_existente = cliente
                            break
                    if not cliente_existente:
                        cliente_existente = clientes_por_cnpj[0]
                    
                    id_cliente_correto = str(cliente_existente['id'])
                    print(f"  📌 Usando cliente existente: {cliente_existente['name']} (ID: {id_cliente_correto})")
                    situacao = f"Com cliente: {cliente_existente['name']} (ID Auvo: {id_cliente_correto}) [CNPJ existente]"
                else:
                    # Antes de criar, fazer uma última verificação: re-buscar clientes por CNPJ
                    # (pode ter sido atualizado manualmente no Auvo desde a busca inicial)
                    if cpf_cnpj_admin:
                        print(f"⚠️  Cliente '{nome_para_criar}' não encontrado. Verificando CNPJ {cpf_cnpj_admin} novamente no Auvo...")
                        clientes_auvo_atualizados = client.get_customers(active=True)
                        
                        # Verificar se CNPJ existe agora
                        for cliente_atual in clientes_auvo_atualizados:
                            cpf_cnpj_atual = normalize_cpf_cnpj(cliente_atual.get('cpfCnpj'))
                            if cpf_cnpj_atual == cpf_cnpj_admin:
                                # CNPJ existe! Usar esse cliente
                                id_cliente_correto = str(cliente_atual.get('id'))
                                nome_cliente_atual = cliente_atual.get('description') or cliente_atual.get('name')
                                print(f"  ✅ CNPJ encontrado no Auvo (atualizado recentemente): {nome_cliente_atual} (ID: {id_cliente_correto})")
                                situacao = f"Com cliente: {nome_cliente_atual} (ID Auvo: {id_cliente_correto}) [CNPJ verificado]"
                                
                                # Atualizar o mapa para futuras iterações
                                if cpf_cnpj_admin not in auvo_clientes_por_cpfcnpj:
                                    auvo_clientes_por_cpfcnpj[cpf_cnpj_admin] = []
                                auvo_clientes_por_cpfcnpj[cpf_cnpj_admin].append({
                                    'id': cliente_atual.get('id'),
                                    'name': nome_cliente_atual,
                                    'cpfCnpj': cliente_atual.get('cpfCnpj'),
                                    'address': cliente_atual.get('address', ''),
                                    'active': cliente_atual.get('active', True)
                                })
                                
                                # Pular para a seção de atualização
                                clientes_encontrados = [auvo_clientes_por_cpfcnpj[cpf_cnpj_admin][-1]]
                                break
                        
                        if clientes_encontrados:
                            # CNPJ foi encontrado na re-busca, não criar cliente
                            pass  # Continua para a seção de atualização abaixo
                        else:
                            # CNPJ realmente não existe, criar cliente
                            print(f"  📝 Criando novo cliente no Auvo...")
                    else:
                        # Sem CNPJ, criar cliente direto
                        print(f"⚠️  Cliente '{nome_para_criar}' não encontrado no Auvo para RCD {mac}")
                        print(f"  📝 Criando novo cliente no Auvo (sem CNPJ)...")
                    
                    # Criar cliente se necessário
                    if not clientes_encontrados:
                        # Extrair informações do admin se disponíveis
                        import math
                    
                    # Função auxiliar para sanitizar valores
                    def sanitize_value(val):
                        """Retorna None se valor for NaN, infinito ou inválido"""
                        if val is None:
                            return None
                        if pd.isna(val):
                            return None
                        if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
                            return None
                        if isinstance(val, str) and (not val or val.lower() == 'nan'):
                            return None
                        return val
                    
                    cpf_cnpj = sanitize_value(admin_data.get('cnpj'))
                    address = sanitize_value(admin_data.get('endereco'))
                    latitude_raw = admin_data.get('latitude')
                    longitude_raw = admin_data.get('longitude')
                    
                    # Validar e converter latitude/longitude
                    latitude = None
                    longitude = None
                    
                    # Validar latitude
                    if latitude_raw is not None and not pd.isna(latitude_raw):
                        try:
                            lat_float = float(latitude_raw)
                            if not math.isnan(lat_float) and not math.isinf(lat_float):
                                latitude = lat_float
                        except (ValueError, TypeError):
                            pass
                    
                    # Validar longitude
                    if longitude_raw is not None and not pd.isna(longitude_raw):
                        try:
                            lon_float = float(longitude_raw)
                            if not math.isnan(lon_float) and not math.isinf(lon_float):
                                longitude = lon_float
                        except (ValueError, TypeError):
                            pass
                    
                    # Criar cliente (com ou sem CNPJ)
                    new_customer_id = client.create_customer(
                        name=nome_para_criar,
                        cpf_cnpj=cpf_cnpj,
                        address=address,
                        latitude=latitude,
                        longitude=longitude
                    )
                    
                    if new_customer_id:
                        id_cliente_correto = str(new_customer_id)
                        situacao = f"Com cliente: {nome_para_criar} (ID Auvo: {id_cliente_correto}) [CRIADO]"
                        # Adicionar aos mapas para futuras referências
                        cliente_info = {
                            'id': new_customer_id,
                            'name': nome_para_criar,
                            'cpfCnpj': cpf_cnpj or '',
                            'address': address or '',
                            'active': True
                        }
                        
                        # Adicionar ao mapa por CNPJ se houver
                        if cpf_cnpj_admin:
                            if cpf_cnpj_admin not in auvo_clientes_por_cpfcnpj:
                                auvo_clientes_por_cpfcnpj[cpf_cnpj_admin] = []
                            auvo_clientes_por_cpfcnpj[cpf_cnpj_admin].append(cliente_info)
                        
                        # Adicionar ao mapa por nome (fantasia ou cliente)
                        nome_criado_normalizado = normalize_cliente_name(nome_para_criar)
                        if nome_criado_normalizado:
                            if nome_criado_normalizado not in auvo_clientes_por_nome:
                                auvo_clientes_por_nome[nome_criado_normalizado] = []
                            auvo_clientes_por_nome[nome_criado_normalizado].append(cliente_info)
                    else:
                        print(f"  ❌ Não foi possível criar cliente '{nome_para_criar}'")
                        continue
        
        elif mac in admin_dispositivos_macs:
            # RCD está em dispositivos mas sem instalação
            id_cliente_correto = None
            situacao = "Sem cliente (em dispositivos)"
        else:
            # RCD não está no Admin
            continue
        
        # Montar lista de atualizações necessárias
        updates = []
        
        # Atualizar cliente se necessário
        cliente_mudou = False
        if id_cliente_correto != id_cliente_auvo_atual:
            cliente_mudou = True
            if id_cliente_correto:
                # Associar cliente
                updates.append({
                    "op": "replace",
                    "path": "associatedCustomerId",
                    "value": int(id_cliente_correto)
                })
            else:
                # Remover cliente
                updates.append({
                    "op": "replace",
                    "path": "associatedCustomerId",
                    "value": 0
                })
        
        # Pular se não há mudanças
        if not updates:
            continue
        
        # Executar atualização
        print(f"\n[{idx + 1}/{len(auvo_rcds)}] Atualizando RCD {mac} (ID: {id_auvo})...")
        print(f"  Situação: {situacao}")
        
        if cliente_mudou:
            print(f"  Cliente Atual: {id_cliente_auvo_atual if id_cliente_auvo_atual else 'SEM_CLIENTE'}")
            print(f"  Cliente Correto: {id_cliente_correto if id_cliente_correto else 'SEM_CLIENTE'}")
        
        success = client.update_equipment(id_auvo, updates)
        
        if success:
            print(f"  ✅ Atualizado com sucesso")
            atualizacoes_sucesso.append({
                'MAC': mac,
                'ID_AUVO': id_auvo,
                'CLIENTE_ANTERIOR': id_cliente_auvo_atual if id_cliente_auvo_atual else 'SEM_CLIENTE',
                'CLIENTE_NOVO': id_cliente_correto if id_cliente_correto else 'SEM_CLIENTE',
                'SITUACAO': situacao
            })
        else:
            print(f"  ❌ Falha na atualização (possível erro de validação de data de garantia)")
            atualizacoes_falha.append({
                'MAC': mac,
                'ID_AUVO': id_auvo,
                'CLIENTE_ESPERADO': id_cliente_correto if id_cliente_correto else 'SEM_CLIENTE',
                'SITUACAO': situacao,
                'OBSERVACAO': 'Possível erro de validação de garantia no Auvo'
            })
        
        # Pequeno delay para não sobrecarregar a API
        time.sleep(0.2)
    
    # 9. Resumo
    print("\n" + "="*80)
    print("RESUMO DAS ATUALIZAÇÕES")
    print("="*80)
    print(f"✅ Atualizações bem-sucedidas: {len(atualizacoes_sucesso)}")
    print(f"❌ Atualizações falhadas: {len(atualizacoes_falha)}")
    
    # 10. Salvar log (APPEND ao arquivo existente)
    csv_dir = os.path.join(base_dir, "csv")
    os.makedirs(csv_dir, exist_ok=True)
    
    if atualizacoes_sucesso:
        log_path = os.path.join(csv_dir, "atualizacoes_sucesso.csv")
        
        # Verificar se arquivo já existe para fazer append
        file_exists = os.path.exists(log_path)
        
        with open(log_path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=atualizacoes_sucesso[0].keys(), delimiter=';')
            if not file_exists:
                writer.writeheader()
            writer.writerows(atualizacoes_sucesso)
        print(f"\n✅ Log de sucessos salvo em: {log_path}")
    
    if atualizacoes_falha:
        log_path = os.path.join(csv_dir, "atualizacoes_falha.csv")
        with open(log_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=atualizacoes_falha[0].keys(), delimiter=';')
            writer.writeheader()
            writer.writerows(atualizacoes_falha)
        print(f"❌ Log de falhas salvo em: {log_path}")
    
    print("\n✅ Processo de atualização concluído!")


if __name__ == "__main__":
    try:
        import pandas
        import requests
    except ImportError:
        print("Bibliotecas necessárias não instaladas. Execute: pip install pandas requests")
        sys.exit(1)
    
    # Confirmação antes de executar
    print("⚠️  ATENÇÃO: Este script irá atualizar os CLIENTES dos RCDs no Auvo!")
    print("TODOS os RCDs serão processados.")
    resposta = input("\nDeseja continuar? (sim/não): ").strip().lower()
    
    if resposta == 'sim':
        main()
    else:
        print("Operação cancelada pelo usuário.")
