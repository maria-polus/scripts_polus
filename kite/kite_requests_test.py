"""
kite_requests_test.py
Script para testar todas as requisições da API Kite Platform.
Mostra cada endpoint, sua função, exemplo de uso e resultado do teste.

Requisitos: requests
pip install requests
"""

import os
import time
import requests
import urllib.parse
from datetime import datetime

# --- CONFIGURAÇÃO ---
BASE_URL_SIM = "https://kiteplatform-api.telefonica.com:8010/services/REST/GlobalM2M/Inventory/v13/r12/sim"
BASE_URL_SERVICEPACK = "https://kiteplatform-api.telefonica.com:8010/services/REST/GlobalM2M/ServicePacks/v2/r12/servicePack"

BASE_DIR = os.path.dirname(__file__)
CERT_DIR = os.path.join(BASE_DIR, "certificates")
CERT = os.path.join(CERT_DIR, "cert_and_key.pem")
VERIFY = True

TOKEN = os.environ.get("KITE_TOKEN", "your_kite_api_token_here")

TIMEOUT = 30

JSON_HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/json",
}

# --- CLASSES DE RESULTADO ---
class TestResult:
    def __init__(self, name, description, endpoint, status="", response_data=None, error=None, duration=0):
        self.name = name
        self.description = description
        self.endpoint = endpoint
        self.status = status
        self.response_data = response_data
        self.error = error
        self.duration = duration
        self.success = status == 200

    def __str__(self):
        status_icon = "✅" if self.success else "❌"
        result = f"\n{status_icon} {self.name}\n"
        result += f"   Descrição: {self.description}\n"
        result += f"   Endpoint: {self.endpoint}\n"
        result += f"   Status HTTP: {self.status}\n"
        result += f"   Tempo de resposta: {self.duration:.2f}s\n"
        
        if self.success:
            if self.response_data:
                result += f"   Dados recebidos: {self._format_response()}\n"
        else:
            result += f"     Erro: {self.error}\n"
        
        return result

    def _format_response(self):
        if not self.response_data:
            return "Nenhum dado"
        
        if isinstance(self.response_data, dict):
            # Mostra apenas as chaves principais e contagem
            keys = list(self.response_data.keys())
            summary = ", ".join(keys[:5])
            if len(keys) > 5:
                summary += f", ... (+{len(keys)-5} campos)"
            return f"{{{summary}}}"
        elif isinstance(self.response_data, list):
            return f"Array com {len(self.response_data)} itens"
        else:
            return str(self.response_data)[:100]

# --- FUNÇÕES DE TESTE ---

def make_request(url, method="GET", json_data=None, description=""):
    """Faz uma requisição e retorna o resultado formatado"""
    start_time = time.time()
    
    try:
        if method.upper() == "GET":
            response = requests.get(
                url,
                headers=JSON_HEADERS,
                cert=CERT,
                verify=VERIFY,
                timeout=TIMEOUT
            )
        else:
            response = requests.request(
                method,
                url,
                headers=JSON_HEADERS,
                json=json_data,
                cert=CERT,
                verify=VERIFY,
                timeout=TIMEOUT
            )
        
        duration = time.time() - start_time
        
        if response.status_code == 200:
            return response.status_code, response.json(), None, duration
        else:
            return response.status_code, None, f"HTTP {response.status_code}: {response.text[:200]}", duration
            
    except requests.exceptions.SSLError as e:
        duration = time.time() - start_time
        return None, None, f"Erro SSL/TLS: {str(e)[:200]}", duration
    except requests.exceptions.Timeout as e:
        duration = time.time() - start_time
        return None, None, f"Timeout após {TIMEOUT}s", duration
    except Exception as e:
        duration = time.time() - start_time
        return None, None, f"Erro: {str(e)[:200]}", duration


def test_list_sims():
    """Testa listagem de SIMs com paginação"""
    url = f"{BASE_URL_SIM}?maxBatchSize=5&startIndex=0"
    status, data, error, duration = make_request(url)
    
    description = "Lista todos os chips M2M (SIMs) com suporte a paginação. Retorna dados de ICCID, IMSI, status, consumo, etc."
    
    return TestResult(
        name="1. Listar SIMs (GET /sim)",
        description=description,
        endpoint=url,
        status=status,
        response_data=data,
        error=error,
        duration=duration
    )


def test_get_sim_by_id(sim_data=None):
    """Testa busca de um SIM específico por ID usando formato icc:{iccid}"""
    if not sim_data:
        list_result = test_list_sims()
        if list_result.success and list_result.response_data:
            sims = list_result.response_data.get("subscriptionData", [])
            if sims:
                sim_data = sims[0]
    
    if not sim_data:
        return TestResult(
            name="2. Buscar SIM por ID (GET /sim/{id})",
            description="Retorna detalhes completos de um chip específico pelo ICCID (formato: icc:{iccid}).",
            endpoint=f"{BASE_URL_SIM}/{{id}}",
            status=None,
            error="Não foi possível obter dados de SIM para teste",
            duration=0
        )
    
    icc = sim_data.get("icc")
    if not icc:
        return TestResult(
            name="2. Buscar SIM por ID (GET /sim/{id})",
            description="Retorna detalhes completos de um chip específico pelo ICCID (formato: icc:{iccid}).",
            endpoint=f"{BASE_URL_SIM}/{{id}}",
            status=None,
            error="ICC não disponível no SIM retornado",
            duration=0
        )
    
    # Formato usado pela API Kite: icc:{iccid} com URL encoding
    sim_id_variant = f"icc:{icc}"
    sim_id_encoded = urllib.parse.quote(sim_id_variant, safe='')
    url = f"{BASE_URL_SIM}/{sim_id_encoded}"
    
    status, data, error, duration = make_request(url)
    
    description = "Retorna detalhes completos de um chip específico pelo ICCID (formato: icc:{iccid})."
    
    return TestResult(
        name="2. Buscar SIM por ID (GET /sim/{id})",
        description=description,
        endpoint=url,
        status=status,
        response_data=data,
        error=error,
        duration=duration
    )


def test_get_sim_location(sim_data=None):
    """Testa endpoint de localização de um SIM usando formato icc:{iccid}"""
    if not sim_data:
        list_result = test_list_sims()
        if list_result.success and list_result.response_data:
            sims = list_result.response_data.get("subscriptionData", [])
            if sims:
                sim_data = sims[0]
    
    if not sim_data:
        return TestResult(
            name="3. Buscar localização do SIM (GET /sim/{id}/location)",
            description="Retorna dados de localização automática do chip (latitude, longitude, código postal, timestamp).",
            endpoint=f"{BASE_URL_SIM}/{{id}}/location",
            status=None,
            error="Não foi possível obter dados de SIM para teste",
            duration=0
        )
    
    icc = sim_data.get("icc")
    if not icc:
        return TestResult(
            name="3. Buscar localização do SIM (GET /sim/{id}/location)",
            description="Retorna dados de localização automática do chip (latitude, longitude, código postal, timestamp).",
            endpoint=f"{BASE_URL_SIM}/{{id}}/location",
            status=None,
            error="ICC não disponível no SIM retornado",
            duration=0
        )
    
    # Formato usado pela API Kite: icc:{iccid} com URL encoding
    sim_id_variant = f"icc:{icc}"
    sim_id_encoded = urllib.parse.quote(sim_id_variant, safe='')
    url = f"{BASE_URL_SIM}/{sim_id_encoded}/location"
    
    status, data, error, duration = make_request(url)
    
    description = "Retorna dados de localização automática do chip (latitude, longitude, código postal, timestamp)."
    
    return TestResult(
        name="3. Buscar localização do SIM (GET /sim/{id}/location)",
        description=description,
        endpoint=url,
        status=status,
        response_data=data,
        error=error,
        duration=duration
    )


def test_list_servicepacks():
    """Testa listagem de planos (service packs)"""
    url = f"{BASE_URL_SERVICEPACK}?maxBatchSize=10&startIndex=0"
    status, data, error, duration = make_request(url)
    
    description = "Lista todos os planos (service packs) disponíveis com seus IDs e nomes. Usado para mapear servicePackId → nome do plano."
    
    return TestResult(
        name="4. Listar Service Packs (GET /servicePack)",
        description=description,
        endpoint=url,
        status=status,
        response_data=data,
        error=error,
        duration=duration
    )


def test_get_servicepack_by_id(sp_id=None):
    """Testa busca de um service pack específico"""
    if not sp_id:
        list_result = test_list_servicepacks()
        if list_result.success and list_result.response_data:
            packs = list_result.response_data.get("servicePacks", [])
            if packs:
                sp_id = packs[0].get("id")
    
    if not sp_id:
        return TestResult(
            name="5. Buscar Service Pack por ID (GET /servicePack/{id})",
            description="Retorna detalhes completos de um plano específico pelo seu ID.",
            endpoint=f"{BASE_URL_SERVICEPACK}/{{id}}",
            status=None,
            error="Não foi possível obter um Service Pack ID válido para teste",
            duration=0
        )
    
    url = f"{BASE_URL_SERVICEPACK}/{sp_id}"
    status, data, error, duration = make_request(url)
    
    description = "Retorna detalhes completos de um plano específico pelo seu ID."
    
    return TestResult(
        name="5. Buscar Service Pack por ID (GET /servicePack/{id})",
        description=description,
        endpoint=url,
        status=status,
        response_data=data,
        error=error,
        duration=duration
    )


def run_all_tests():
    """Executa todos os testes e exibe os resultados"""
    print("="*80)
    print(" TESTE DAS APIS KITE PLATFORM")
    print("="*80)
    print(f"Data/Hora: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print(f"Token: {'***' + TOKEN[-10:] if len(TOKEN) > 10 else '***'}")
    print(f"Certificado: {CERT}")
    print(f"Timeout: {TIMEOUT}s")
    print("="*80)
    
    results = []
    
    # Teste 1: Listar SIMs
    print("\n Testando listagem de SIMs...")
    result = test_list_sims()
    results.append(result)
    print(result)
    
    # Extrai dados do primeiro SIM para próximos testes
    sim_data = None
    if result.success and result.response_data:
        sims = result.response_data.get("subscriptionData", [])
        if sims:
            sim_data = sims[0]
    
    # Teste 2: Buscar SIM por ID
    print("\n Testando busca de SIM por ID (formato icc:{iccid})...")
    result = test_get_sim_by_id(sim_data)
    results.append(result)
    print(result)
    
    # Teste 3: Buscar localização
    print("\n Testando busca de localização (formato icc:{iccid})...")
    result = test_get_sim_location(sim_data)
    results.append(result)
    print(result)
    
    # Teste 4: Listar Service Packs
    print("\n Testando listagem de Service Packs...")
    result = test_list_servicepacks()
    results.append(result)
    print(result)
    
    # Extrai Service Pack ID para próximo teste
    sp_id = None
    if result.success and result.response_data:
        packs = result.response_data.get("servicePacks", [])
        if packs:
            sp_id = packs[0].get("id")
    
    # Teste 5: Buscar Service Pack por ID
    print("\n Testando busca de Service Pack por ID...")
    result = test_get_servicepack_by_id(sp_id)
    results.append(result)
    print(result)
    
    # Resumo final
    print("\n" + "="*80)
    print(" RESUMO DOS TESTES")
    print("="*80)
    
    passed = sum(1 for r in results if r.success)
    failed = len(results) - passed
    
    print(f"Total de testes: {len(results)}")
    print(f"✅ Passou: {passed}")
    print(f"❌ Falhou: {failed}")
    
    if failed > 0:
        print("\n  Testes com falha:")
        for r in results:
            if not r.success:
                print(f"   - {r.name}")
                print(f"     Erro: {r.error}")
    
    print("\n ENDPOINTS DISPONÍVEIS:")
    print("   • GET  /sim                    - Listar SIMs com paginação")
    print("   • GET  /sim/{id}               - Detalhes de um SIM específico (formato: icc:{iccid})")
    print("   • GET  /sim/{id}/location      - Localização de um SIM")
    print("   • GET  /servicePack            - Listar planos disponíveis")
    print("   • GET  /servicePack/{id}       - Detalhes de um plano específico")
    
    print("="*80)
    
    return results


def main():
    """Função principal"""
    try:
        results = run_all_tests()
        
        # Retorna código de saída baseado nos resultados
        if all(r.success for r in results):
            print("\n Todos os testes passaram!")
            return 0
        else:
            print("\n  Alguns testes falharam. Verifique os erros acima.")
            return 1
            
    except KeyboardInterrupt:
        print("\n\n  Testes interrompidos pelo usuário.")
        return 130
    except Exception as e:
        print(f"\n\n Erro inesperado: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
