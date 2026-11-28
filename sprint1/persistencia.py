import json

from . import modelos as estado
from .modelos import Ativo, Vulnerabilidade


class PersistenciaJSON:
    def __init__(self, repositorio, caminho="dados/dados.json"):
        self._repositorio = repositorio
        self._caminho = caminho

    def salvar(self):
        lista_ativos = [
            ativo.to_dict() for ativo in self._repositorio.ativos.values()
        ]

        with open(self._caminho, "w", encoding="utf-8") as arquivo:
            json.dump(lista_ativos, arquivo, indent=4, ensure_ascii=False)

        print("Dados salvos com sucesso.")

    def carregar(self):
        try:
            with open(self._caminho, "r", encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
        except FileNotFoundError:
            self._repositorio.limpar()
            return
        except json.JSONDecodeError:
            print("O arquivo de dados está inválido. Iniciando sem dados.")
            self._repositorio.limpar()
            return

        if not isinstance(dados, list):
            print("O arquivo de dados deve conter uma lista (array) de ativos.")
            self._repositorio.limpar()
            return

        self._repositorio.limpar()

        maior_id_vuln = 0

        for dados_ativo in dados:
            objeto_ativo = Ativo.from_dict(dados_ativo)
            self._repositorio.cadastrar(objeto_ativo)

            for dados_vuln in dados_ativo.get("vulnerabilidades", []):
                id_vuln = int(dados_vuln["id"])
                if id_vuln > maior_id_vuln:
                    maior_id_vuln = id_vuln
                self._repositorio.restaurar_vulnerabilidade(
                    objeto_ativo.id,
                    id_vuln,
                    Vulnerabilidade.from_dict(dados_vuln),
                )

        self._repositorio.restaurar_proximo_id_vulnerabilidade(maior_id_vuln + 1)

_persistencia_padrao = PersistenciaJSON(estado.repositorio_ativos)


def salvar_dados():
    _persistencia_padrao.salvar()


def carregar_dados():
    _persistencia_padrao.carregar()
