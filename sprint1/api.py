from typing import Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import numpy as np

from . import modelos as estado
from .modelos import (
    Severidade,
    StatusAtivo,
    StatusTratamento,
    TipoAtivo,
)
from .gestores import GestorAtivos, GestorVulnerabilidades
from .persistencia import PersistenciaJSON
from .servicos_cve import ServicoNVD
from .analise_risco import AnaliseRisco

app = FastAPI(
    title="API de Gestão de Ativos e Risco Cibernético - Corretora",
    description="Backend para inventário de ativos, consulta CVSS/NVD e análise de risco linear (I - A)x = b.",
    version="1.0.0",
)

persistencia = PersistenciaJSON(estado.repositorio_ativos, caminho="dados/dados.json")
gestor_ativos = GestorAtivos(estado.repositorio_ativos)
gestor_vulnerabilidades = GestorVulnerabilidades(estado.repositorio_ativos)
analise_risco = AnaliseRisco(estado.repositorio_ativos)

persistencia.carregar()


class AtivoEntrada(BaseModel):
    id_ativo: int = Field(example=10)
    hostname: str = Field(example="portal-corretora")
    responsavel: str = Field(example="Camila")
    tipo: str = Field(
        example="PORTAL_CLIENTE",
        description="ESTACAO_TRABALHO, DISPOSITIVO_MOVEL, BANCO_DE_DADOS ou PORTAL_CLIENTE",
    )
    status: str = Field(default="ATIVO", description="ATIVO, INATIVO ou EM_MANUTENCAO")
    setor: str = Field(example="Atendimento")
    descricao: str = Field(example="Portal web de cotação e apólices")
    detalhes: dict[str, Any] = Field(
        default_factory=dict,
        example={"url": "https://portal.corretora.com.br", "possui_certificado_ssl": True},
    )


class VulnerabilidadeEntrada(BaseModel):
    severidade: str = Field(example="CRITICA", description="SEGURA, BAIXA, MEDIA, ALTA ou CRITICA")
    status: str = Field(default="ABERTA", description="ABERTA, EM_TRATAMENTO, CORRIGIDA ou ACEITA_COMO_RISCO")
    descricao: str = Field(default="", example="Execução remota de código")
    cve: str = Field(default="", example="CVE-2021-44228")
    cvss_manual: float | None = Field(default=None, ge=0.0, le=10.0)


class DependenciaEntrada(BaseModel):
    id_origem: int = Field(example=20, description="ID do equipamento origem do risco (j)")
    peso: float = Field(gt=0.0, lt=1.0, example=0.35, description="Peso A_ij entre 0 e 1")


@app.get("/", tags=["Status"])
def status_servidor():
    return {
        "status": "online",
        "total_ativos": len(estado.repositorio_ativos.ativos),
        "documentacao": "/docs",
    }


@app.get("/ativos", tags=["Ativos"])
def listar_ativos():
    return [ativo.to_dict() for ativo in estado.repositorio_ativos.ativos.values()]


@app.post("/ativos", status_code=201, tags=["Ativos"])
def cadastrar_ativo(dados: AtivoEntrada):
    try:
        tipo_enum = TipoAtivo[dados.tipo.strip().upper()]
        status_enum = StatusAtivo[dados.status.strip().upper()]

        ativo = gestor_ativos.cadastrar(
            id_ativo=dados.id_ativo,
            hostname=dados.hostname.strip(),
            responsavel=dados.responsavel.strip(),
            tipo=tipo_enum,
            status=status_enum,
            setor=dados.setor,
            descricao=dados.descricao,
            detalhes=dados.detalhes,
        )
        persistencia.salvar()
        return {"mensagem": "Ativo cadastrado com sucesso.", "ativo": ativo.to_dict()}
    except KeyError as erro:
        raise HTTPException(status_code=400, detail=f"Valor inválido para enum: {erro}")
    except (ValueError, TypeError) as erro:
        raise HTTPException(status_code=400, detail=str(erro))


@app.delete("/ativos/{id_ativo}", tags=["Ativos"])
def remover_ativo(id_ativo: int):
    if gestor_ativos.buscar_por_id(id_ativo) is None:
        raise HTTPException(status_code=404, detail=f"Ativo {id_ativo} não encontrado.")
    gestor_ativos.remover(id_ativo)
    persistencia.salvar()
    return {"mensagem": f"Ativo {id_ativo} removido com sucesso."}


@app.post("/ativos/{id_ativo}/vulnerabilidades", status_code=201, tags=["Vulnerabilidades"])
def adicionar_vulnerabilidade(id_ativo: int, dados: VulnerabilidadeEntrada):
    if gestor_ativos.buscar_por_id(id_ativo) is None:
        raise HTTPException(status_code=404, detail=f"Ativo {id_ativo} não encontrado.")

    try:
        sev_enum = Severidade[dados.severidade.strip().upper()]
        status_enum = StatusTratamento[dados.status.strip().upper()]
        cve_limpo = dados.cve.strip().upper()

        score_nvd = ServicoNVD.buscar_score_cvss(cve_limpo) if cve_limpo else None
        score_final = score_nvd if score_nvd is not None else (dados.cvss_manual or 0.0)

        id_vuln = gestor_vulnerabilidades.cadastrar(
            id_ativo=id_ativo,
            severidade=sev_enum,
            status=status_enum,
            descricao=dados.descricao,
            cve=cve_limpo,
            cvss=score_final,
        )
        persistencia.salvar()
        return {
            "mensagem": "Vulnerabilidade registrada com sucesso.",
            "id_vulnerabilidade": id_vuln,
            "origem_cvss": "API NVD" if score_nvd is not None else "Manual/Fallback",
            "cvss_aplicado": score_final,
        }
    except KeyError as erro:
        raise HTTPException(status_code=400, detail=f"Valor inválido para enum: {erro}")
    except ValueError as erro:
        raise HTTPException(status_code=400, detail=str(erro))


@app.post("/ativos/{id_ativo}/dependencias", status_code=201, tags=["Dependências"])
def adicionar_dependencia(id_ativo: int, dados: DependenciaEntrada):
    try:
        ativo = gestor_ativos.adicionar_dependencia(id_ativo, dados.id_origem, dados.peso)
        persistencia.salvar()
        return {
            "mensagem": "Dependência registrada com sucesso.",
            "dependencias_atuais": ativo.dependencias,
        }
    except ValueError as erro:
        raise HTTPException(status_code=400, detail=str(erro))


@app.get("/analise-risco", tags=["Análise Matemática"])
def obter_analise_risco():
    try:
        resultado = analise_risco.calcular()
        return {
            "matriz_M": resultado["matriz_M"].tolist(),
            "vetor_v": resultado["vetor_v"].tolist(),
            "matriz_A": resultado["matriz_A"].tolist(),
            "determinante": resultado["determinante"],
            "numero_condicao": resultado["numero_condicao"],
            "resultados": resultado["resultados"],
        }
    except (ValueError, np.linalg.LinAlgError) as erro:
        raise HTTPException(status_code=400, detail=str(erro))