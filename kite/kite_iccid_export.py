"""
kite_iccid_export.py
Requisitos: requests, pandas
pip install requests pandas
"""

import os
import sys
import time
import requests
import pandas as pd
from dotenv import load_dotenv

# Carregar variáveis de ambiente do arquivo .env
load_dotenv()

BASE_URL_SIM = "https://kiteplatform-api.telefonica.com:8010/services/REST/GlobalM2M/Inventory/v13/r12/sim"
BASE_URL_SERVICEPACK = "https://kiteplatform-api.telefonica.com:8010/services/REST/GlobalM2M/ServicePacks/v2/r12/servicePack"

BASE_DIR = os.path.dirname(__file__)
CERT_DIR = os.path.join(BASE_DIR, "certificates")
CERT = os.path.join(CERT_DIR, "cert_and_key.pem")
VERIFY = True  

TOKEN = os.environ.get("KITE_TOKEN", "your_kite_api_token_here")

CSV_DIR = os.path.join(BASE_DIR, "csv")

OUT_CSV = os.path.join(CSV_DIR, "iccid_list.csv")
OUT_NEAR_LIMIT_CSV = os.path.join(CSV_DIR, "iccid_near_limit.csv")
OUT_STATS_CSV = os.path.join(CSV_DIR, "iccid_stats.csv")

TIMEOUT = 60

JSON_HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/json",
}

NEAR_THRESHOLD = 0.80 # 80% da franquia mensal = "próximo do limite"

def request_with_backoff(url, headers=None, method="GET", json=None, max_retries=5):
    if headers is None:
        headers = JSON_HEADERS

    delay = 1
    for attempt in range(max_retries):
        try:
            if method.upper() == "GET":
                r = requests.get(
                    url,
                    headers=headers,
                    cert=CERT,
                    verify=VERIFY,
                    timeout=TIMEOUT,
                )
            else:
                r = requests.request(
                    method,
                    url,
                    headers=headers,
                    json=json,
                    cert=CERT,
                    verify=VERIFY,
                    timeout=TIMEOUT,
                )

            # Sucesso
            if r.status_code == 200:
                return r

            # Erros transitórios (tenta de novo)
            if r.status_code in (429, 500, 502, 503, 504):
                print(f"Status {r.status_code}, retrying in {delay}s...")
            else:
                # 4xx e outros: não adianta insistir
                print(f"Erro {r.status_code}: {r.text}")
                raise SystemExit(f"Falha não transitória (HTTP {r.status_code}).")

        except requests.exceptions.SSLError as e:
            raise SystemExit(f"Erro SSL/TLS: {e}. Verifique cert/key/CA e TLSv1.2.")
        except Exception as e:
            print(f"Erro de requisição: {e}. Tentando de novo em {delay}s...")

        time.sleep(delay)
        delay *= 2

    raise SystemExit("Falha após várias tentativas.")

def fetch_sims(max_batch_size=500):
    """
    Busca todos os chips usando paginação por startIndex/maxBatchSize.
    """
    print("🔍 Buscando todos os SIMs (com paginação por startIndex/maxBatchSize)...")

    all_sims = []
    start_index = 0
    page = 1

    while True:
        url = f"{BASE_URL_SIM}?maxBatchSize={max_batch_size}&startIndex={start_index}"
        print(f"→ Página {page} | startIndex={start_index} | URL: {url}")

        resp = request_with_backoff(url)
        data = resp.json()

        sims = data.get("subscriptionData") or []

        if not sims:
            print("🚫 Nenhum SIM retornado nessa página. Fim da paginação.")
            break

        all_sims.extend(sims)
        print(f"✅ {len(sims)} chips nesta página, total até agora: {len(all_sims)}")

        # Se veio menos do que pedimos, provavelmente acabou
        if len(sims) < max_batch_size:
            print("📭 Página final (menos elementos que maxBatchSize).")
            break

        start_index += len(sims)
        page += 1
        time.sleep(0.3)

    print(f"\n📦 Total geral retornado: {len(all_sims)} SIMs.")
    return all_sims

def fetch_servicepacks():
    """
    Busca todos os servicePacks para mapear servicePackId -> nome do plano.
    maxBatchSize aqui tem limite <= 50 (pela mensagem de erro da API).
    """
    print("\n🔍 Buscando lista de planos (servicePacks)...")
    servicepacks = {}
    start_index = 0
    max_batch_size = 50
    page = 1

    while True:
        url = f"{BASE_URL_SERVICEPACK}?maxBatchSize={max_batch_size}&startIndex={start_index}"
        print(f"→ ServicePack página {page} | startIndex={start_index} | URL: {url}")

        resp = request_with_backoff(url)
        data = resp.json()

        sps = data.get("servicePacks") or []
        if not sps:
            print("🚫 Nenhum servicePack retornado nessa página. Fim.")
            break

        for sp in sps:
            sp_id = sp.get("id")
            sp_name = sp.get("name")
            if sp_id:
                servicepacks[str(sp_id)] = sp_name

        print(f"✅ {len(sps)} servicePacks nesta página, total: {len(servicepacks)}")

        if len(sps) < max_batch_size:
            break

        start_index += len(sps)
        page += 1
        time.sleep(0.2)

    print(f"📦 Total de planos carregados: {len(servicepacks)}")
    return servicepacks

def get_limit_from_plan_name(plan_name):
    """Deduz o limite mensal em bytes a partir do nome do plano."""
    if not plan_name:
        return 0
    
    plan_name = plan_name.upper()
    
    if "1 GB" in plan_name:
        return 1024 * 1024 * 1024
    elif "500 MB" in plan_name:
        return 500 * 1024 * 1024
    elif "200 MB" in plan_name:
        return 200 * 1024 * 1024
    elif "100 MB" in plan_name:
        return 100 * 1024 * 1024
    elif "20MB" in plan_name:
        return 20 * 1024 * 1024
    
    return 0

def _to_int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0

def _to_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0

def bytes_to_mb(x):
    try:
        x = int(x)
        return round(x / (1024 * 1024), 2) if x > 0 else None
    except (TypeError, ValueError):
        return None

def normalize_to_dataframe(sims, servicepacks):
    rows = []

    for s in sims:
        icc = s.get("icc")
        imsi = s.get("imsi")
        msisdn = s.get("msisdn")
        alias = s.get("alias")
        sim_model = s.get("simModel")
        sim_type = s.get("simType")
        life_cycle = s.get("lifeCycleState")
        service_pack_id = s.get("servicePackId")
        plan_name = servicepacks.get(str(service_pack_id)) if service_pack_id is not None else None

        gprs_status = str(s.get("gprsStatus"))
        ip_status = str(s.get("ipStatus"))

        cons_daily = (s.get("consumptionDaily") or {}).get("data") or {}
        cons_monthly = (s.get("consumptionMonthly") or {}).get("data") or {}

        daily_limit = _to_int(cons_daily.get("limit"))
        daily_used = _to_int(cons_daily.get("value"))
        daily_remaining = (daily_limit - daily_used) if daily_limit > 0 else None

        monthly_used = _to_int(cons_monthly.get("value"))
        
        monthly_limit_api = _to_int(cons_monthly.get("limit"))
        monthly_limit_deduced = get_limit_from_plan_name(plan_name)
        monthly_limit = max(monthly_limit_api, monthly_limit_deduced)
        
        monthly_remaining = (monthly_limit - monthly_used) if monthly_limit > 0 else None

        daily_limit_mb = bytes_to_mb(daily_limit)
        daily_used_mb = bytes_to_mb(daily_used)
        daily_remaining_mb = bytes_to_mb(daily_remaining) if daily_remaining is not None else None

        monthly_limit_mb = bytes_to_mb(monthly_limit)
        monthly_used_mb = bytes_to_mb(monthly_used)
        monthly_remaining_mb = bytes_to_mb(monthly_remaining) if monthly_remaining is not None else None

        expense_monthly = s.get("expenseMonthly") or {}
        total_over = expense_monthly.get("totalOver") or {}
        data_over = expense_monthly.get("dataOver") or {}

        total_over_limit = _to_float(total_over.get("limit"))
        total_over_value = _to_float(total_over.get("value"))

        data_over_limit = _to_float(data_over.get("limit"))
        data_over_value = _to_float(data_over.get("value"))

        rows.append({
            "icc": icc,
            "imsi": imsi,
            "msisdn": msisdn,
            "alias": alias,
            "simModel": sim_model,
            "simType": sim_type,
            "lifeCycleState": life_cycle,

            "servicePackId": service_pack_id,
            "servicePackName": plan_name,

            "gprsStatus": gprs_status,
            "ipStatus": ip_status,

            "data_daily_limit_bytes": daily_limit,
            "data_daily_used_bytes": daily_used,
            "data_daily_remaining_bytes": daily_remaining,
            "data_daily_limit_MB": daily_limit_mb,
            "data_daily_used_MB": daily_used_mb,
            "data_daily_remaining_MB": daily_remaining_mb,

            "data_monthly_limit_bytes": monthly_limit,
            "data_monthly_used_bytes": monthly_used,
            "data_monthly_remaining_bytes": monthly_remaining,
            "data_monthly_limit_MB": monthly_limit_mb,
            "data_monthly_used_MB": monthly_used_mb,
            "data_monthly_remaining_MB": monthly_remaining_mb,

            "expense_monthly_totalOver_limit": total_over_limit,
            "expense_monthly_totalOver_value": total_over_value,
            "expense_monthly_dataOver_limit": data_over_limit,
            "expense_monthly_dataOver_value": data_over_value,
        })

    df = pd.DataFrame(rows)
    return df

def save_iccid_list(df):
    os.makedirs(CSV_DIR, exist_ok=True)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print(f"✅ Arquivo principal salvo: {OUT_CSV}")

def generate_usage_reports(df):
    """
    Gera:
      - iccid_near_limit.csv: chips próximos do limite mensal
      - iccid_stats.csv: estatísticas globais e por plano
    """
    # Garantir tipos numéricos (usando os valores CORRIGIDOS do df)
    df["data_monthly_used_bytes"] = pd.to_numeric(df["data_monthly_used_bytes"], errors="coerce").fillna(0)
    df["data_monthly_limit_bytes"] = pd.to_numeric(df["data_monthly_limit_bytes"], errors="coerce").fillna(0) # Este agora contém o limite real do plano ou 0

    # Percentual de uso (só onde há limite > 0)
    df["monthly_usage_ratio"] = 0.0
    mask_limit = df["data_monthly_limit_bytes"] > 0
    df.loc[mask_limit, "monthly_usage_ratio"] = (
        df.loc[mask_limit, "data_monthly_used_bytes"] / df.loc[mask_limit, "data_monthly_limit_bytes"]
    )

    df["monthly_usage_percent"] = (df["monthly_usage_ratio"] * 100).round(2)

    # Chips próximos do limite
    # Isso agora usará o limite CORRIGIDO
    near_limit_mask = (df["data_monthly_limit_bytes"] > 0) & (df["monthly_usage_ratio"] >= NEAR_THRESHOLD)
    df_near = df.loc[near_limit_mask].copy()
    df_near.sort_values(by="monthly_usage_ratio", ascending=False, inplace=True)

    df_near_cols = [
        "icc", "alias", "servicePackName", "data_monthly_limit_MB", 
        "data_monthly_used_MB", "monthly_usage_percent", "lifeCycleState", 
        "data_monthly_remaining_MB"
    ]
    df_near[df_near_cols].to_csv(OUT_NEAR_LIMIT_CSV, index=False, encoding="utf-8")
    print(f"✅ Arquivo de chips próximos do limite salvo: {OUT_NEAR_LIMIT_CSV}")
    print(f"   → Total de chips próximos do limite (>{NEAR_THRESHOLD*100:.0f}%): {len(df_near)}")

    total_used_bytes = df["data_monthly_used_bytes"].sum()
    total_limit_bytes = df["data_monthly_limit_bytes"].sum()
    chips_count = len(df)

    total_used_mb = bytes_to_mb(total_used_bytes)
    total_limit_mb = bytes_to_mb(total_limit_bytes)

    if total_used_mb is not None and chips_count > 0:
        avg_used_mb = round(total_used_mb / chips_count, 2)
    else:
        avg_used_mb = None

    stats_rows = []

    stats_rows.append({
        "scope": "GLOBAL",
        "servicePackName": "TODOS",
        "chips_count": int(chips_count),
        "total_used_MB": total_used_mb,
        "total_limit_MB": total_limit_mb,
        "avg_used_MB": avg_used_mb,
        "near_limit_chips": int(len(df_near)),
    })

    if "servicePackName" in df.columns:
        grouped = df.groupby("servicePackName", dropna=False)
        for plan, g in grouped:
            plan_name_str = plan if plan is not pd.NA and plan is not None else "SEM PLANO (DESCONHECIDO)"
            
            total_used_bytes_plan = g["data_monthly_used_bytes"].sum()
            total_limit_bytes_plan = g["data_monthly_limit_bytes"].sum()
            
            chips_count_plan = len(g)

            total_used_mb_plan = bytes_to_mb(total_used_bytes_plan)
            total_limit_mb_plan = bytes_to_mb(total_limit_bytes_plan)
            
            if total_used_mb_plan is not None and chips_count_plan > 0:
                avg_used_mb_plan = round(total_used_mb_plan / chips_count_plan, 2)
            else:
                avg_used_mb_plan = None

            near_plan_mask = (g["data_monthly_limit_bytes"] > 0) & (g["monthly_usage_ratio"] >= NEAR_THRESHOLD)
            near_plan = g.loc[near_plan_mask]


            stats_rows.append({
                "scope": "PLAN",
                "servicePackName": plan_name_str,
                "chips_count": int(chips_count_plan),
                "total_used_MB": total_used_mb_plan,
                "total_limit_MB": total_limit_mb_plan,
                "avg_used_MB": avg_used_mb_plan,
                "near_limit_chips": int(len(near_plan)),
            })

    stats_df = pd.DataFrame(stats_rows)
    stats_df.to_csv(OUT_STATS_CSV, index=False, encoding="utf-8")
    print(f"✅ Arquivo de estatísticas salvo: {OUT_STATS_CSV}")

    print("\nResumo geral de uso (mês atual):")
    print(f"- Total de internet gasta (todos os chips): {total_used_mb} MB")
    print(f"- Total de franquia somada: {total_limit_mb} MB")
    print(f"- Média de consumo por chip: {avg_used_mb} MB/chip")
    print(f"- Chips próximos do limite (> {NEAR_THRESHOLD*100:.0f}%): {len(df_near)}")

def main():
    os.makedirs(CSV_DIR, exist_ok=True)
    
    sims = fetch_sims()
    servicepacks = fetch_servicepacks()
    df = normalize_to_dataframe(sims, servicepacks)

    save_iccid_list(df)
    generate_usage_reports(df)

if __name__ == "__main__":
    main()