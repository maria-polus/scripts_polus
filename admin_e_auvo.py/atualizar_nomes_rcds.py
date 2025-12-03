# -*- coding: utf-8 -*-
"""
Atualiza os nomes (description) dos RCDs no Auvo com os apelidos do painel admin
"""
import pandas as pd
import requests
import json
import sys
from datetime import datetime, timedelta
import time
import os
from dotenv import load_dotenv

# Carregar variáveis de ambiente do arquivo .env
load_dotenv()

API_KEY = os.environ.get("AUVO_API_KEY", "")
API_TOKEN = os.environ.get("AUVO_API_TOKEN", "")

if not API_KEY or not API_TOKEN:
    print("❌ ERRO: Credenciais AUVO_API_KEY e AUVO_API_TOKEN não configuradas!")
    print("   Configure as variáveis de ambiente ou crie um arquivo .env")
    sys.exit(1)

BASE_URL = "https://api.auvo.com.br/v2"


class AuvoAPIClient:
    def __init__(self, api_key, api_token):
        self.base_url = BASE_URL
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

    def get_equipments(self, page_size=100):
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        all_equipments = []
        current_page = 1
        
        import math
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

    def update_equipment(self, equipment_id, updates, max_retries=3):
        if not self._check_token_validity():
            raise Exception("Não autenticado")

        for attempt in range(max_retries):
            try:
                response = requests.patch(
                    f"{self.base_url}/equipments/{equipment_id}",
                    headers=self.headers,
                    json=updates,
                    timeout=60
                )
                response.raise_for_status()
                return True

            except requests.exceptions.HTTPError as e:
                print(f"❌ Erro HTTP: {e.response.status_code} - {e.response.text}")
                return False
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    print(f"⚠️  Erro de conexão (tentativa {attempt + 1}/{max_retries}), aguardando {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    print(f"❌ Erro de conexão após {max_retries} tentativas")
                    return False
            except Exception as e:
                print(f"❌ Erro inesperado: {str(e)}")
                return False
        
        return False


def normalize_mac(mac):
    if pd.isna(mac):
        return None
    mac_str = str(mac).strip().strip('"').upper()
    mac_str = mac_str.replace(':', '').replace('-', '').replace('.', '')
    return mac_str if mac_str else None


def main():
    print("=" * 80)
    print("ATUALIZAR NOMES DOS RCDs NO AUVO - Apelidos do Painel Admin")
    print("=" * 80)
    
    # Ler CSV de instalações do admin
    base_dir = os.path.dirname(__file__)
    parent_dir = os.path.dirname(base_dir)
    admin_csv = os.path.join(parent_dir, "painel_admin", "instalacoes_left_joint_estabelecimentos_202511271047_202511280953.csv")
    
    if not os.path.exists(admin_csv):
        print(f"❌ Arquivo não encontrado: {admin_csv}")
        return
    
    print(f"\n📖 Lendo instalações do Painel Admin...")
    df_admin = pd.read_csv(admin_csv, dtype=str)
    
    # Criar mapa MAC -> apelido
    mac_apelido_map = {}
    for _, row in df_admin.iterrows():
        mac = normalize_mac(row.get('mac'))
        apelido = row.get('apelido')
        
        if mac and apelido and not pd.isna(apelido):
            apelido_clean = str(apelido).strip()
            if apelido_clean:
                mac_apelido_map[mac] = apelido_clean
    
    print(f"✅ {len(mac_apelido_map)} RCDs com apelido no Admin")
    
    if len(mac_apelido_map) == 0:
        print("\n⚠️  Nenhum RCD com apelido encontrado!")
        return
    
    # Mostrar alguns exemplos
    print(f"\nExemplos dos primeiros 5:")
    for idx, (mac, apelido) in enumerate(list(mac_apelido_map.items())[:5], 1):
        print(f"  {idx}. {mac}: '{apelido}'")
    
    # Confirmar
    resposta = input(f"\n⚠️  Deseja atualizar os nomes de {len(mac_apelido_map)} RCDs no Auvo? (sim/não): ").strip().lower()
    if resposta != 'sim':
        print("❌ Operação cancelada.")
        return
    
    # Autenticar
    print("\n🔐 Autenticando na API do Auvo...")
    client = AuvoAPIClient(API_KEY, API_TOKEN)
    if not client.authenticate():
        print("❌ Falha na autenticação.")
        return
    print("✅ Autenticação bem-sucedida.")
    
    # Buscar equipamentos do Auvo
    print("\n📋 Buscando RCDs do Auvo...")
    equipments = client.get_equipments()
    print(f"✅ {len(equipments)} RCDs encontrados.")
    
    # Criar mapa MAC -> equipamento
    auvo_equipments = {}
    for eq in equipments:
        mac_raw = eq.get('identifier', '')
        mac_normalized = normalize_mac(mac_raw)
        if mac_normalized:
            auvo_equipments[mac_normalized] = {
                'id': eq.get('id'),
                'nome_atual': eq.get('name', '')  # Usar 'name' em vez de 'description'
            }
    
    # Processar atualizações
    print(f"\n🔄 Atualizando nomes de RCDs...")
    print("=" * 80)
    
    sucesso = []
    falha = []
    sem_mudanca = []
    
    total = len(mac_apelido_map)
    
    for idx, (mac, apelido_novo) in enumerate(mac_apelido_map.items(), 1):
        if mac not in auvo_equipments:
            falha.append({
                'MAC': mac,
                'APELIDO_NOVO': apelido_novo,
                'MOTIVO': 'MAC não encontrado no Auvo'
            })
            continue
        
        equip = auvo_equipments[mac]
        equip_id = equip['id']
        nome_atual = equip['nome_atual']
        
        # Verificar se precisa atualizar
        if nome_atual == apelido_novo:
            sem_mudanca.append({
                'MAC': mac,
                'NOME': apelido_novo
            })
            continue
        
        print(f"[{idx}/{total}] {mac} (ID: {equip_id})")
        print(f"  Nome atual: '{nome_atual}'")
        print(f"  Novo nome: '{apelido_novo}'")
        print(f"  Atualizando...")
        
        # Atualizar apenas o nome
        updates = [
            {
                "op": "replace",
                "path": "name",
                "value": apelido_novo
            }
        ]
        
        if client.update_equipment(equip_id, updates):
            print(f"  ✅ Nome atualizado")
            sucesso.append({
                'MAC': mac,
                'ID_AUVO': equip_id,
                'NOME_ANTERIOR': nome_atual,
                'NOME_NOVO': apelido_novo
            })
        else:
            print(f"  ⚠️  Equipamento com erro de validação (dados inválidos no Auvo)")
            falha.append({
                'MAC': mac,
                'ID_AUVO': equip_id,
                'NOME_NOVO': apelido_novo,
                'MOTIVO': 'Erro de validação - possível problema com dados de garantia no Auvo'
            })
        
        # Delay
        time.sleep(0.5)
    
    # Salvar logs
    csv_dir = os.path.join(base_dir, "csv")
    
    if sucesso:
        df_sucesso = pd.DataFrame(sucesso)
        sucesso_path = os.path.join(csv_dir, "nomes_atualizados_sucesso.csv")
        df_sucesso.to_csv(sucesso_path, sep=';', index=False, encoding='utf-8')
        print(f"\n✅ Log de sucessos salvo em: {sucesso_path}")
    
    if falha:
        df_falha = pd.DataFrame(falha)
        falha_path = os.path.join(csv_dir, "nomes_atualizados_falha.csv")
        df_falha.to_csv(falha_path, sep=';', index=False, encoding='utf-8')
        print(f"❌ Log de falhas salvo em: {falha_path}")
    
    # Resumo
    print("\n" + "=" * 80)
    print("RESUMO")
    print("=" * 80)
    print(f"✅ Nomes atualizados com sucesso: {len(sucesso)}")
    print(f"⚪ Sem necessidade de atualização: {len(sem_mudanca)}")
    print(f"❌ Falhas: {len(falha)}")
    print("\n✅ Processo concluído!")


if __name__ == "__main__":
    main()
