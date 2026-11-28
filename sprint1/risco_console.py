import numpy as np
from . import modelos as estado
from .gestores import GestorAtivos
from .analise_risco import AnaliseRisco


class RiscoConsole:
    def __init__(self, gestor_ativos=None, analise_risco=None):
        self.gestor_ativos = gestor_ativos or GestorAtivos(estado.repositorio_ativos)
        self.analise_risco = analise_risco or AnaliseRisco(estado.repositorio_ativos)

    def gerenciar_dependencias(self):
        ativos = estado.repositorio_ativos.ativos
        if len(ativos) < 2:
            print("É necessário ter pelo menos 2 equipamentos cadastrados para criar dependências.")
            return

        print("\nEQUIPAMENTOS DISPONÍVEIS")
        for id_ativo, ativo in ativos.items():
            print(f"ID {id_ativo} - {ativo.hostname} ({ativo.tipo.name})")

        try:
            id_dependente = int(input("\nDigite o ID do equipamento que DEPENDE (recebe o impacto - i): "))
            id_origem = int(input("Digite o ID do equipamento ORIGEM do risco (j): "))
            peso = float(input("Digite o peso da dependência A_ij (ex: 0.3 para 30%): "))

            self.gestor_ativos.adicionar_dependencia(id_dependente, id_origem, peso)
            print("Dependência registrada com sucesso!")
        except ValueError as erro:
            print(f"Erro ao cadastrar dependência: {erro}")

    def exibir_analise_risco(self):
        try:
            relatorio = self.analise_risco.calcular()
        except (ValueError, np.linalg.LinAlgError) as erro:
            print(f"\nNão foi possível calcular o risco: {erro}")
            return

        print("\n" + "=" * 55)
        print("RELATÓRIO DE ANÁLISE DE RISCO (MODELO LINEAR)")
        print("=" * 55)
        print(f"Determinante de (I - A): {relatorio['determinante']:.6f}")
        print(f"Número de Condição:      {relatorio['numero_condicao']:.4f}")
        print("-" * 55)
        print(f"{'ID':<5} | {'Hostname':<20} | {'Risco Próprio (b)':<17} | {'Risco Efetivo (x)':<17}")
        print("-" * 55)

        for item in relatorio["resultados"]:
            print(
                f"{item['id']:<5} | "
                f"{item['hostname']:<20} | "
                f"{item['risco_proprio']:<17.2f} | "
                f"{item['risco_efetivo']:<17.2f}"
            )
        print("=" * 55)