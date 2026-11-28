import urllib.request
import json


class ServicoNVD:
    URL_BASE = "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId="

    @classmethod
    def buscar_score_cvss(cls, cve_id: str):
        """
        Consulta a API v2 do NVD e retorna a nota CVSS (v3.1, v3.0 ou v2.0).
        Retorna float se encontrar ou None em caso de falha/inexistência.
        """
        if not cve_id:
            return None
        cve_limpo = cve_id.strip().upper()
        if not cve_limpo.startswith("CVE-"):
            return None

        url = f"{cls.URL_BASE}{cve_limpo}"
        req = urllib.request.Request(
            url, 
            headers={"User-Agent": "InventoryRiskApp/1.0"}
        )

        try:
            with urllib.request.urlopen(req, timeout=5) as resposta:
                if resposta.status != 200:
                    return None
                dados = json.loads(resposta.read().decode("utf-8"))

            vulnerabilidades = dados.get("vulnerabilities", [])
            if not vulnerabilidades:
                return None

            metricas = vulnerabilidades[0]["cve"].get("metrics", {})

            # 1. Tenta CVSS V3.1
            if "cvssMetricV31" in metricas:
                return float(metricas["cvssMetricV31"][0]["cvssData"]["baseScore"])
            # 2. Tenta CVSS V3.0
            if "cvssMetricV30" in metricas:
                return float(metricas["cvssMetricV30"][0]["cvssData"]["baseScore"])
            # 3. Tenta CVSS V2.0 legado
            if "cvssMetricV2" in metricas:
                return float(metricas["cvssMetricV2"][0]["cvssData"]["baseScore"])

        except Exception:
            return None

        return None