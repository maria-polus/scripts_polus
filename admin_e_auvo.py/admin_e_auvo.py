"""
admin_e_auvo.py
Script para comparar dados de RCD entre Painel Admin e Auvo.

Compara:
1. RCDs cadastrados no painel admin (instalações) vs Auvo
2. RCDs em dispositivos que não têm instalação
3. Verifica se cliente associado está correto

Requisitos: pandas
pip install pandas
"""

import os
import sys
import csv
import pandas as pd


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


def normalize_mac(mac):
    """
    Normaliza o endereço MAC para formato padronizado (uppercase, sem aspas).
    """
    if pd.isna(mac):
        return None
    mac_str = str(mac).strip().strip('"').upper()
    return mac_str if mac_str else None


def normalize_id(id_val):
    """
    Normaliza IDs para string, tratando casos especiais.
    """
    if pd.isna(id_val):
        return None
    id_str = str(id_val).strip()
    if id_str in ['0', 'SEM ASSOCIAÇÃO', '']:
        return None
    return id_str


def main():
    """
    Função principal para comparar RCDs entre Painel Admin e Auvo.
    """
    print("="*80)
    print("COMPARAÇÃO DE RCDs - PAINEL ADMIN vs AUVO")
    print("="*80)
    
    # 1. Definir caminhos dos arquivos
    base_dir = os.path.dirname(__file__)
    parent_dir = os.path.dirname(base_dir)  # Pasta polus (raiz)
    
    admin_instalacoes_csv = os.path.join(parent_dir, "painel_admin", "instalacoes_left_joint_estabelecimentos_202511271047.csv")
    admin_dispositivos_csv = os.path.join(parent_dir, "painel_admin", "dispositivos_202511271049.csv")
    auvo_rcd_csv = os.path.join(parent_dir, "auvo", "csv", "inventario_equipamentos_rcd.csv")
    
    # 2. Verificar existência dos arquivos
    print("\n📂 Verificando arquivos necessários...")
    
    if not os.path.exists(admin_instalacoes_csv):
        print(f"❌ Arquivo de instalações do Admin não encontrado: {admin_instalacoes_csv}")
        return
    
    if not os.path.exists(admin_dispositivos_csv):
        print(f"❌ Arquivo de dispositivos do Admin não encontrado: {admin_dispositivos_csv}")
        return
    
    if not os.path.exists(auvo_rcd_csv):
        print(f"❌ Arquivo de RCD do Auvo não encontrado: {auvo_rcd_csv}")
        print("Execute o script auvo_equipments_rcd.py primeiro.")
        return
    
    print("✅ Todos os arquivos encontrados.")
    
    # 3. Ler arquivos CSV
    print("\n📖 Lendo dados dos CSVs...")
    
    try:
        # Admin - Instalações (RCDs com cliente)
        df_instalacoes = pd.read_csv(admin_instalacoes_csv, dtype=str)
        print(f"  ✅ Admin Instalações: {len(df_instalacoes)} registros")
        
        # Admin - Dispositivos (todos os RCDs)
        df_dispositivos = pd.read_csv(admin_dispositivos_csv, dtype=str)
        print(f"  ✅ Admin Dispositivos: {len(df_dispositivos)} registros")
        
        # Auvo - RCDs
        df_auvo = pd.read_csv(auvo_rcd_csv, sep=';', dtype=str)
        print(f"  ✅ Auvo RCDs: {len(df_auvo)} registros")
        
    except Exception as e:
        print(f"❌ Erro ao ler os arquivos CSV: {e}")
        return
    
    # 4. Normalizar MACs
    print("\n🔄 Normalizando endereços MAC...")
    df_instalacoes['mac_normalized'] = df_instalacoes['mac'].apply(normalize_mac)
    df_dispositivos['mac_normalized'] = df_dispositivos['mac'].apply(normalize_mac)
    df_auvo['mac_normalized'] = df_auvo['MAC'].apply(normalize_mac)
    
    # 5. Criar dicionários para busca rápida
    # Admin Instalações: MAC -> Cliente
    admin_instalacoes_map = {}
    for _, row in df_instalacoes.iterrows():
        mac = row['mac_normalized']
        if mac:
            admin_instalacoes_map[mac] = {
                'id_cliente': normalize_id(row.get('id_cliente')),
                'nome_cliente': row.get('cliente', 'N/A'),
                'nome_fantasia': row.get('nome_fantasia', 'N/A')
            }
    
    # Admin Dispositivos: todos os MACs
    admin_dispositivos_macs = set(df_dispositivos['mac_normalized'].dropna())
    
    # Auvo: MAC -> Dados
    auvo_map = {}
    for _, row in df_auvo.iterrows():
        mac = row['mac_normalized']
        if mac:
            auvo_map[mac] = {
                'id_auvo': row.get('ID_AUVO'),
                'id_cliente': normalize_id(row.get('ID_CLIENTE'))
            }
    
    print(f"  ✅ {len(admin_instalacoes_map)} RCDs com instalação no Admin")
    print(f"  ✅ {len(admin_dispositivos_macs)} RCDs cadastrados no Admin")
    print(f"  ✅ {len(auvo_map)} RCDs cadastrados no Auvo")
    
    # 6. Análises
    print("\n🔍 Analisando dados...")
    
    rcds_corretos = []
    rcds_cliente_errado = []
    rcds_sem_cliente_auvo = []
    rcds_sem_cliente_admin = []
    rcds_nao_encontrados_auvo = []
    rcds_nao_encontrados_admin = []
    
    # 6.1. Analisar RCDs com instalação no Admin
    for mac, admin_data in admin_instalacoes_map.items():
        auvo_data = auvo_map.get(mac)
        
        if not auvo_data:
            # RCD no Admin mas não no Auvo
            rcds_nao_encontrados_auvo.append({
                'MAC': mac,
                'CLIENTE_ADMIN': admin_data['nome_cliente'],
                'ID_CLIENTE_ADMIN': admin_data['id_cliente'],
                'STATUS': 'RCD não cadastrado no Auvo'
            })
            continue
        
        # RCD existe em ambos
        id_cliente_admin = admin_data['id_cliente']
        id_cliente_auvo = auvo_data['id_cliente']
        
        registro = {
            'MAC': mac,
            'ID_AUVO': auvo_data['id_auvo'],
            'CLIENTE_ADMIN': admin_data['nome_cliente'],
            'ID_CLIENTE_ADMIN': id_cliente_admin if id_cliente_admin else 'SEM_CLIENTE',
            'ID_CLIENTE_AUVO': id_cliente_auvo if id_cliente_auvo else 'SEM_CLIENTE'
        }
        
        if id_cliente_admin == id_cliente_auvo:
            registro['STATUS'] = 'CORRETO'
            rcds_corretos.append(registro)
        elif not id_cliente_auvo:
            registro['STATUS'] = 'SEM_CLIENTE_NO_AUVO'
            rcds_sem_cliente_auvo.append(registro)
        else:
            registro['STATUS'] = 'CLIENTE_ERRADO'
            rcds_cliente_errado.append(registro)
    
    # 6.2. Analisar RCDs que estão no Auvo mas não têm instalação no Admin
    for mac, auvo_data in auvo_map.items():
        if mac not in admin_instalacoes_map:
            # Verificar se está nos dispositivos
            if mac in admin_dispositivos_macs:
                rcds_sem_cliente_admin.append({
                    'MAC': mac,
                    'ID_AUVO': auvo_data['id_auvo'],
                    'ID_CLIENTE_AUVO': auvo_data['id_cliente'] if auvo_data['id_cliente'] else 'SEM_CLIENTE',
                    'STATUS': 'RCD sem instalação no Admin (está em dispositivos)'
                })
            else:
                rcds_nao_encontrados_admin.append({
                    'MAC': mac,
                    'ID_AUVO': auvo_data['id_auvo'],
                    'ID_CLIENTE_AUVO': auvo_data['id_cliente'] if auvo_data['id_cliente'] else 'SEM_CLIENTE',
                    'STATUS': 'RCD não encontrado no Admin'
                })
    
    # 7. Exibir resumo
    print("\n" + "="*80)
    print("RESUMO DA COMPARAÇÃO")
    print("="*80)
    print(f"✅ RCDs com dados CORRETOS: {len(rcds_corretos)}")
    print(f"❌ RCDs com CLIENTE ERRADO no Auvo: {len(rcds_cliente_errado)}")
    print(f"⚠️  RCDs SEM CLIENTE no Auvo (mas têm no Admin): {len(rcds_sem_cliente_auvo)}")
    print(f"⚠️  RCDs SEM INSTALAÇÃO no Admin (em dispositivos): {len(rcds_sem_cliente_admin)}")
    print(f"🔍 RCDs no Admin mas NÃO no Auvo: {len(rcds_nao_encontrados_auvo)}")
    print(f"🔍 RCDs no Auvo mas NÃO no Admin: {len(rcds_nao_encontrados_admin)}")
    
    # 8. Salvar CSVs
    csv_dir = os.path.join(base_dir, "csv")
    os.makedirs(csv_dir, exist_ok=True)
    
    print("\n💾 Salvando resultados em CSVs...")
    
    if rcds_corretos:
        save_to_csv(rcds_corretos, os.path.join(csv_dir, "rcds_dados_corretos.csv"))
    else:
        print("ℹ️  Nenhum RCD com dados corretos.")
    
    if rcds_cliente_errado:
        save_to_csv(rcds_cliente_errado, os.path.join(csv_dir, "rcds_cliente_errado_auvo.csv"))
    else:
        print("ℹ️  Nenhum RCD com cliente errado.")
    
    if rcds_sem_cliente_auvo:
        save_to_csv(rcds_sem_cliente_auvo, os.path.join(csv_dir, "rcds_sem_cliente_auvo.csv"))
    else:
        print("ℹ️  Nenhum RCD sem cliente no Auvo.")
    
    if rcds_sem_cliente_admin:
        save_to_csv(rcds_sem_cliente_admin, os.path.join(csv_dir, "rcds_sem_instalacao_admin.csv"))
    else:
        print("ℹ️  Nenhum RCD sem instalação no Admin.")
    
    if rcds_nao_encontrados_auvo:
        save_to_csv(rcds_nao_encontrados_auvo, os.path.join(csv_dir, "rcds_nao_encontrados_auvo.csv"))
    else:
        print("ℹ️  Todos os RCDs do Admin estão no Auvo.")
    
    if rcds_nao_encontrados_admin:
        save_to_csv(rcds_nao_encontrados_admin, os.path.join(csv_dir, "rcds_nao_encontrados_admin.csv"))
    else:
        print("ℹ️  Todos os RCDs do Auvo estão no Admin.")
    
    print("\n✅ Comparação concluída com sucesso!")


if __name__ == "__main__":
    try:
        import pandas
    except ImportError:
        print("A biblioteca 'pandas' não está instalada. Execute: pip install pandas")
        sys.exit(1)
    
    main()
