import numpy as np

class AnaliseRisco:
    def __init__(self, repositorio):
        self._repositorio = repositorio

    def calcular(self):
        ativos = list(self._repositorio.ativos.values())
        n = len(ativos)
        if n == 0:
            raise ValueError("Não há equipamentos cadastrados para análise de risco.")

        # Mapeia id_ativo -> índice na matriz (0 a n-1)
        indice_por_id = {}
        for idx, ativo in enumerate(ativos):
            indice_por_id[ativo.id] = idx

        # Coleta todas as vulnerabilidades cadastradas nos ativos
        todas_vulnerabilidades = []
        for ativo in ativos:
            for _, vuln in ativo.listar_vulnerabilidades():
                todas_vulnerabilidades.append((ativo.id, vuln))

        m = len(todas_vulnerabilidades)

        # 1. Monta Matriz de Incidência M (n x m) e Vetor de Severidade v (m)
        M = np.zeros((n, m), dtype=float)
        v = np.zeros(m, dtype=float)

        for j, (id_ativo_afetado, vuln) in enumerate(todas_vulnerabilidades):
            i = indice_por_id[id_ativo_afetado]
            M[i, j] = 1.0
            # Usa nota CVSS; se for 0, pode usar fallback baseado no enum Severidade
            v[j] = vuln.cvss if vuln.cvss > 0 else float(vuln.severidade.value * 2)

        # 2. Calcula Risco Próprio b = M * v ponderado pelo fator polimórfico
        lista_fatores = []
        for ativo in ativos:
            fator = ativo.fator_exposicao()
            lista_fatores.append(fator)

        fatores = np.array(lista_fatores, dtype=float)
        b = (M @ v) * fatores if m > 0 else np.zeros(n, dtype=float)

        # 3. Monta Matriz de Dependências A (n x n)
        A = np.zeros((n, n), dtype=float)
        for i, ativo in enumerate(ativos):
            for id_origem, peso in ativo.dependencias.items():
                if id_origem in indice_por_id:
                    j = indice_por_id[id_origem]
                    A[i, j] = peso

        # 4. Monta sistema (I - A)x = b e verifica invertibilidade
        I = np.eye(n, dtype=float)
        sistema = I - A

        det = np.linalg.det(sistema)
        num_condicao = np.linalg.cond(sistema)

        # Verifica singularidade considerando tolerância de ponto flutuante
        if np.isclose(det, 0.0, atol=1e-12) or num_condicao > 1e12:
            raise np.linalg.LinAlgError(
                f"A matriz (I - A) não é invertível ou é mal condicionada "
                f"(det = {det:.2e}, cond = {num_condicao:.2e}). Revise as dependências."
            )

        # 5. Resolve o sistema linear diretamente sem inverter matriz explicitamente
        x = np.linalg.solve(sistema, b)

        resultados = []
        for i, ativo in enumerate(ativos):
            resultados.append({
                "id": ativo.id,
                "hostname": ativo.hostname,
                "tipo": ativo.tipo.name,
                "risco_proprio": float(b[i]),
                "risco_efetivo": float(x[i]),
            })

        return {
            "matriz_M": M,
            "vetor_v": v,
            "matriz_A": A,
            "determinante": float(det),
            "numero_condicao": float(num_condicao),
            "resultados": resultados,
        }