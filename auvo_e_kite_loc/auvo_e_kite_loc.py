"""
auvo_e_kite_loc.py
Script para comparar localizações de chips entre dados da Kite e Auvo.

Compara as coordenadas (latitude e longitude) de cada chip:
- Kite: fonte de verdade (localização correta)
- Auvo: localização registrada no sistema

Requisitos: pandas
pip install pandas
"""

import os
import sys
import csv
import pandas as pd
from math import radians, sin, cos, sqrt, atan2


def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calcula a distância em metros entre dois pontos geográficos usando a fórmula de Haversine.
    """
    # Raio da Terra em metros
    R = 6371000
    
    # Converter graus para radianos
    lat1_rad = radians(lat1)
    lat2_rad = radians(lat2)
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)
    
    # Fórmula de Haversine
    a = sin(delta_lat / 2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon / 2)**2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    distance = R * c
    
    return distance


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


def normalize_iccid(iccid):
    """
    Normaliza o ICCID removendo espaços e convertendo para string.
    """
    if pd.isna(iccid):
        return None
    return str(iccid).strip()


def normalize_coordinate(coord):
    """
    Normaliza coordenadas (latitude/longitude) para float.
    Retorna None se o valor for inválido.
    """
    if pd.isna(coord) or coord == '' or coord == 'N/A':
        return None
    try:
        return float(coord)
    except (ValueError, TypeError):
        return None


def main():
    """
    Função principal para comparar localizações de chips entre Kite e Auvo.
    """
    print("="*80)
    print("COMPARAÇÃO DE LOCALIZAÇÃO DE CHIPS - KITE vs AUVO")
    print("="*80)
    
    # 1. Definir caminhos dos arquivos
    base_dir = os.path.dirname(__file__)
    
    kite_csv = os.path.join(base_dir, "..", "kite", "csv", "iccid_location_only.csv")
    auvo_equipments_csv = os.path.join(base_dir, "..", "auvo", "csv", "inventario_equipamentos_filtrados_conectividade_chip.csv")
    auvo_locations_csv = os.path.join(base_dir, "..", "auvo", "csv", "equipamentos_com_localizacao.csv")
    
    # 2. Verificar existência dos arquivos
    print("\n📂 Verificando arquivos necessários...")
    
    if not os.path.exists(kite_csv):
        print(f"❌ Arquivo da Kite não encontrado: {kite_csv}")
        return
    
    if not os.path.exists(auvo_equipments_csv):
        print(f"❌ Arquivo de equipamentos Auvo não encontrado: {auvo_equipments_csv}")
        return
    
    if not os.path.exists(auvo_locations_csv):
        print(f"❌ Arquivo de localizações Auvo não encontrado: {auvo_locations_csv}")
        print("Execute o script auvo_clients_location.py primeiro.")
        return
    
    print("✅ Todos os arquivos encontrados.")
    
    # 3. Ler arquivos CSV
    print("\n📖 Lendo dados dos CSVs...")
    
    try:
        # Kite: iccid e localização
        df_kite = pd.read_csv(kite_csv, sep=',', dtype=str)
        print(f"  ✅ Kite: {len(df_kite)} registros")
        
        # Auvo equipamentos: iccid (identificador único)
        df_auvo_eq = pd.read_csv(auvo_equipments_csv, sep=';', dtype=str)
        print(f"  ✅ Auvo Equipamentos: {len(df_auvo_eq)} registros")
        
        # Auvo localizações: equipamento + cliente + localização
        df_auvo_loc = pd.read_csv(auvo_locations_csv, sep=';', dtype=str)
        print(f"  ✅ Auvo Localizações: {len(df_auvo_loc)} registros")
        
    except Exception as e:
        print(f"❌ Erro ao ler os arquivos CSV: {e}")
        return
    
    # 4. Normalizar ICCIDs
    print("\n🔄 Normalizando ICCIDs...")
    df_kite['icc_normalized'] = df_kite['icc'].apply(normalize_iccid)
    df_auvo_eq['iccid_normalized'] = df_auvo_eq['IDENTIFICADOR_UNICO'].apply(normalize_iccid)
    
    # 5. Criar dicionário de equipamentos Auvo (ICCID -> ID_AUVO)
    auvo_iccid_map = {}
    for _, row in df_auvo_eq.iterrows():
        iccid = row['iccid_normalized']
        if iccid and iccid != 'N/A':
            auvo_iccid_map[iccid] = {
                'ID_AUVO': row['ID_AUVO'],
                'NOME_EQUIPAMENTO': row['NOME_EQUIPAMENTO'],
                'ID_CLIENTE': row['ID_CLIENTE_OU_STATUS']
            }
    
    # 6. Criar dicionário de localizações Auvo (ID_AUVO -> Localização)
    auvo_location_map = {}
    for _, row in df_auvo_loc.iterrows():
        id_auvo = row['ID_EQUIPAMENTO']
        auvo_location_map[id_auvo] = {
            'NOME_CLIENTE': row['NOME_CLIENTE'],
            'LATITUDE': normalize_coordinate(row['LATITUDE']),
            'LONGITUDE': normalize_coordinate(row['LONGITUDE'])
        }
    
    # 7. Comparar localizações
    print("\n🔍 Comparando localizações...")
    
    chips_corretos = []
    chips_incorretos = []
    chips_sem_localizacao_auvo = []
    chips_sem_localizacao_kite = []
    chips_nao_encontrados = []
    
    # Tolerância: 1000 metros (1 km) de diferença
    # Considera aceitável devido à precisão do GPS e variações de endereço
    TOLERANCE_METERS = 1000
    
    for _, kite_row in df_kite.iterrows():
        iccid = kite_row['icc_normalized']
        
        if not iccid:
            continue
        
        # Localização da Kite (fonte de verdade)
        kite_lat = normalize_coordinate(kite_row.get('loc_latitude'))
        kite_lon = normalize_coordinate(kite_row.get('loc_longitude'))
        kite_alias = kite_row.get('alias', iccid)
        
        # Buscar equipamento no Auvo
        auvo_eq = auvo_iccid_map.get(iccid)
        
        if not auvo_eq:
            chips_nao_encontrados.append({
                'ICCID': iccid,
                'ALIAS_KITE': kite_alias,
                'KITE_LATITUDE': kite_lat if kite_lat else 'N/A',
                'KITE_LONGITUDE': kite_lon if kite_lon else 'N/A',
                'STATUS': 'Chip não encontrado no Auvo'
            })
            continue
        
        # Buscar localização do equipamento no Auvo
        auvo_loc = auvo_location_map.get(auvo_eq['ID_AUVO'])
        
        if not auvo_loc:
            chips_sem_localizacao_auvo.append({
                'ICCID': iccid,
                'ID_EQUIPAMENTO': auvo_eq['ID_AUVO'],
                'NOME_EQUIPAMENTO': auvo_eq['NOME_EQUIPAMENTO'],
                'KITE_LATITUDE': kite_lat if kite_lat else 'N/A',
                'KITE_LONGITUDE': kite_lon if kite_lon else 'N/A',
                'AUVO_LATITUDE': 'N/A',
                'AUVO_LONGITUDE': 'N/A',
                'STATUS': 'Equipamento sem cliente associado no Auvo'
            })
            continue
        
        auvo_lat = auvo_loc['LATITUDE']
        auvo_lon = auvo_loc['LONGITUDE']
        nome_cliente = auvo_loc['NOME_CLIENTE']
        
        # Verificar se alguma coordenada está faltando
        if kite_lat is None or kite_lon is None:
            chips_sem_localizacao_kite.append({
                'ICCID': iccid,
                'ID_EQUIPAMENTO': auvo_eq['ID_AUVO'],
                'NOME_EQUIPAMENTO': auvo_eq['NOME_EQUIPAMENTO'],
                'NOME_CLIENTE': nome_cliente,
                'KITE_LATITUDE': 'N/A',
                'KITE_LONGITUDE': 'N/A',
                'AUVO_LATITUDE': auvo_lat if auvo_lat else 'N/A',
                'AUVO_LONGITUDE': auvo_lon if auvo_lon else 'N/A',
                'STATUS': 'Sem localização na Kite'
            })
            continue
        
        if auvo_lat is None or auvo_lon is None:
            chips_sem_localizacao_auvo.append({
                'ICCID': iccid,
                'ID_EQUIPAMENTO': auvo_eq['ID_AUVO'],
                'NOME_EQUIPAMENTO': auvo_eq['NOME_EQUIPAMENTO'],
                'NOME_CLIENTE': nome_cliente,
                'KITE_LATITUDE': kite_lat,
                'KITE_LONGITUDE': kite_lon,
                'AUVO_LATITUDE': 'N/A',
                'AUVO_LONGITUDE': 'N/A',
                'STATUS': 'Sem localização no Auvo (cliente sem coordenadas)'
            })
            continue
        
        # Calcular distância entre coordenadas
        distance = haversine_distance(kite_lat, kite_lon, auvo_lat, auvo_lon)
        
        registro = {
            'ICCID': iccid,
            'ID_EQUIPAMENTO': auvo_eq['ID_AUVO'],
            'NOME_EQUIPAMENTO': auvo_eq['NOME_EQUIPAMENTO'],
            'NOME_CLIENTE': nome_cliente,
            'KITE_LATITUDE': kite_lat,
            'KITE_LONGITUDE': kite_lon,
            'AUVO_LATITUDE': auvo_lat,
            'AUVO_LONGITUDE': auvo_lon,
            'DISTANCIA_METROS': round(distance, 2)
        }
        
        if distance <= TOLERANCE_METERS:
            registro['STATUS'] = 'CORRETO'
            chips_corretos.append(registro)
        else:
            registro['STATUS'] = 'INCORRETO'
            chips_incorretos.append(registro)
    
    # 8. Exibir resumo
    print("\n" + "="*80)
    print("RESUMO DA COMPARAÇÃO")
    print("="*80)
    print(f"✅ Chips com localização CORRETA: {len(chips_corretos)}")
    print(f"❌ Chips com localização INCORRETA: {len(chips_incorretos)}")
    print(f"⚠️  Chips sem localização no Auvo: {len(chips_sem_localizacao_auvo)}")
    print(f"⚠️  Chips sem localização na Kite: {len(chips_sem_localizacao_kite)}")
    print(f"🔍 Chips não encontrados no Auvo: {len(chips_nao_encontrados)}")
    
    # 9. Análise de proximidade: qual cliente está mais próximo de cada chip
    print("\n" + "="*80)
    print("ANÁLISE DE PROXIMIDADE - CHIP vs TODOS OS CLIENTES")
    print("="*80)
    
    # 9.1. Criar lista de todos os clientes com coordenadas válidas
    clientes_validos = []
    for _, row in df_auvo_loc.iterrows():
        lat = normalize_coordinate(row['LATITUDE'])
        lon = normalize_coordinate(row['LONGITUDE'])
        
        if lat is not None and lon is not None:
            clientes_validos.append({
                'ID_CLIENTE': row['ID_CLIENTE'],
                'NOME_CLIENTE': row['NOME_CLIENTE'],
                'LATITUDE': lat,
                'LONGITUDE': lon
            })
    
    print(f"\n✅ {len(clientes_validos)} clientes com coordenadas válidas para análise.")
    
    chips_com_cliente_proximo = []
    chips_longe_de_clientes = []
    chips_multiplos_clientes = []
    
    # 9.2. Para cada chip com localização da Kite, encontrar cliente mais próximo
    for _, kite_row in df_kite.iterrows():
        iccid = kite_row['icc_normalized']
        
        if not iccid:
            continue
        
        kite_lat = normalize_coordinate(kite_row.get('loc_latitude'))
        kite_lon = normalize_coordinate(kite_row.get('loc_longitude'))
        
        # Ignorar chips sem localização na Kite
        if kite_lat is None or kite_lon is None:
            continue
        
        # Buscar equipamento no Auvo
        auvo_eq = auvo_iccid_map.get(iccid)
        if not auvo_eq:
            continue
        
        # Verificar se o chip tem cliente associado no Auvo
        id_cliente_auvo = auvo_eq['ID_CLIENTE']
        tem_cliente_auvo = id_cliente_auvo and id_cliente_auvo not in ['0', 'SEM ASSOCIAÇÃO']
        
        # Calcular distância para todos os clientes e armazenar clientes próximos (≤ 1km)
        clientes_proximos = []
        
        for cliente in clientes_validos:
            distancia = haversine_distance(
                kite_lat, kite_lon,
                cliente['LATITUDE'], cliente['LONGITUDE']
            )
            
            if distancia <= 1000:
                clientes_proximos.append({
                    'cliente': cliente,
                    'distancia': distancia
                })
        
        # Ordenar por distância
        clientes_proximos.sort(key=lambda x: x['distancia'])
        
        # Se há múltiplos clientes próximos (mais de 1) e tem cliente no Auvo
        if len(clientes_proximos) > 1 and tem_cliente_auvo:
            # Adicionar cada cliente próximo como linha separada
            for idx, cp in enumerate(clientes_proximos, 1):
                chips_multiplos_clientes.append({
                    'ICCID': iccid,
                    'CLIENTE_NOME': cp['cliente']['NOME_CLIENTE'],
                    'KITE_LATITUDE': kite_lat,
                    'KITE_LONGITUDE': kite_lon,
                    'DISTANCIA_METROS': round(cp['distancia'], 2),
                    'RANKING': idx,
                    'TOTAL_CLIENTES_PROXIMOS': len(clientes_proximos)
                })
        
        # Registro para cliente mais próximo (chips COM ou SEM cliente no Auvo)
        if clientes_proximos:
            cliente_mais_proximo = clientes_proximos[0]
            
            registro = {
                'ICCID': iccid,
                'NOME_CLIENTE': cliente_mais_proximo['cliente']['NOME_CLIENTE'],
                'KITE_LATITUDE': kite_lat,
                'KITE_LONGITUDE': kite_lon,
                'DISTANCIA_METROS': round(cliente_mais_proximo['distancia'], 2),
                'TOTAL_CLIENTES_PROXIMOS': len(clientes_proximos),
                'STATUS_AUVO': 'COM_CLIENTE' if tem_cliente_auvo else 'SEM_CLIENTE'
            }
            
            chips_com_cliente_proximo.append(registro)
        else:
            # Nenhum cliente próximo (todos estão a > 1km)
            # Buscar o cliente mais próximo mesmo que esteja longe
            cliente_mais_proximo = None
            menor_distancia = float('inf')
            
            for cliente in clientes_validos:
                distancia = haversine_distance(
                    kite_lat, kite_lon,
                    cliente['LATITUDE'], cliente['LONGITUDE']
                )
                
                if distancia < menor_distancia:
                    menor_distancia = distancia
                    cliente_mais_proximo = cliente
            
            if cliente_mais_proximo:
                chips_longe_de_clientes.append({
                    'ICCID': iccid,
                    'NOME_CLIENTE': cliente_mais_proximo['NOME_CLIENTE'],
                    'KITE_LATITUDE': kite_lat,
                    'KITE_LONGITUDE': kite_lon,
                    'DISTANCIA_METROS': round(menor_distancia, 2),
                    'STATUS_AUVO': 'COM_CLIENTE' if tem_cliente_auvo else 'SEM_CLIENTE'
                })
    
    print(f"\n✅ {len(chips_com_cliente_proximo)} chips próximos de clientes (≤ 1km)")
    print(f"⚠️  {len(chips_longe_de_clientes)} chips longe de qualquer cliente (> 1km)")
    print(f"🔄 {len([c for c in chips_multiplos_clientes if c['RANKING'] == 1])} chips com múltiplos clientes próximos")
    
    # 10. Análise de chips com cliente errado no Auvo
    print("\n" + "="*80)
    print("ANÁLISE DE CHIPS COM CLIENTE ERRADO NO AUVO")
    print("="*80)
    
    chips_cliente_errado = []
    
    # Para cada chip que está próximo de clientes (≤ 1km)
    for chip_proximo in chips_com_cliente_proximo:
        iccid = chip_proximo['ICCID']
        cliente_mais_proximo_nome = chip_proximo['NOME_CLIENTE']
        distancia_mais_proximo = chip_proximo['DISTANCIA_METROS']
        
        # Buscar qual cliente está associado no Auvo
        auvo_eq = auvo_iccid_map.get(iccid)
        if not auvo_eq:
            continue
        
        id_cliente_auvo = auvo_eq['ID_CLIENTE']
        
        # Buscar informações do cliente no Auvo
        auvo_loc = auvo_location_map.get(auvo_eq['ID_AUVO'])
        
        if auvo_loc:
            cliente_auvo_nome = auvo_loc['NOME_CLIENTE']
            auvo_lat = auvo_loc['LATITUDE']
            auvo_lon = auvo_loc['LONGITUDE']
            
            # Calcular distância até o cliente registrado no Auvo
            distancia_cliente_auvo = None
            if auvo_lat is not None and auvo_lon is not None:
                distancia_cliente_auvo = haversine_distance(
                    chip_proximo['KITE_LATITUDE'],
                    chip_proximo['KITE_LONGITUDE'],
                    auvo_lat,
                    auvo_lon
                )
            
            # Verificar se o cliente no Auvo é diferente do cliente mais próximo
            if cliente_auvo_nome != cliente_mais_proximo_nome:
                chips_cliente_errado.append({
                    'ICCID': iccid,
                    'CLIENTE_REGISTRADO_AUVO': cliente_auvo_nome,
                    'DISTANCIA_CLIENTE_ERRADO_METROS': round(distancia_cliente_auvo, 2) if distancia_cliente_auvo else 'N/A',
                    'CLIENTE_MAIS_PROXIMO_KITE': cliente_mais_proximo_nome,
                    'DISTANCIA_CLIENTE_CORRETO_METROS': distancia_mais_proximo,
                    'KITE_LATITUDE': chip_proximo['KITE_LATITUDE'],
                    'KITE_LONGITUDE': chip_proximo['KITE_LONGITUDE']
                })
    
    print(f"\n❌ {len(chips_cliente_errado)} chips associados ao cliente errado no Auvo")
    
    # 11. Salvar CSVs
    csv_dir = os.path.join(base_dir, "csv")
    os.makedirs(csv_dir, exist_ok=True)
    
    print("\n💾 Salvando resultados em CSVs...")
    
    if chips_corretos:
        save_to_csv(chips_corretos, os.path.join(csv_dir, "chips_localizacao_correta.csv"))
    else:
        print("ℹ️  Nenhum chip com localização correta para salvar.")
    
    if chips_incorretos:
        save_to_csv(chips_incorretos, os.path.join(csv_dir, "chips_localizacao_incorreta.csv"))
    else:
        print("ℹ️  Nenhum chip com localização incorreta para salvar.")
    
    if chips_sem_localizacao_auvo:
        save_to_csv(chips_sem_localizacao_auvo, os.path.join(csv_dir, "chips_sem_localizacao_auvo.csv"))
    else:
        print("ℹ️  Nenhum chip sem localização no Auvo.")
    
    if chips_sem_localizacao_kite:
        save_to_csv(chips_sem_localizacao_kite, os.path.join(csv_dir, "chips_sem_localizacao_kite.csv"))
    else:
        print("ℹ️  Nenhum chip sem localização na Kite.")
    
    if chips_nao_encontrados:
        save_to_csv(chips_nao_encontrados, os.path.join(csv_dir, "chips_nao_encontrados_auvo.csv"))
    else:
        print("ℹ️  Todos os chips da Kite foram encontrados no Auvo.")
    
    if chips_com_cliente_proximo:
        save_to_csv(chips_com_cliente_proximo, os.path.join(csv_dir, "chips_cliente_mais_proximo.csv"))
    else:
        print("ℹ️  Nenhum chip com cliente próximo.")
    
    if chips_longe_de_clientes:
        save_to_csv(chips_longe_de_clientes, os.path.join(csv_dir, "chips_longe_de_clientes.csv"))
    else:
        print("ℹ️  Nenhum chip longe de clientes.")
    
    if chips_multiplos_clientes:
        save_to_csv(chips_multiplos_clientes, os.path.join(csv_dir, "chips_multiplos_clientes_proximos.csv"))
    else:
        print("ℹ️  Nenhum chip com múltiplos clientes próximos.")
    
    if chips_cliente_errado:
        save_to_csv(chips_cliente_errado, os.path.join(csv_dir, "chips_cliente_errado_auvo.csv"))
    else:
        print("ℹ️  Nenhum chip com cliente errado no Auvo.")
    
    print("\n✅ Comparação concluída com sucesso!")


if __name__ == "__main__":
    try:
        import pandas
    except ImportError:
        print("A biblioteca 'pandas' não está instalada. Execute: pip install pandas")
        sys.exit(1)
    
    main()
