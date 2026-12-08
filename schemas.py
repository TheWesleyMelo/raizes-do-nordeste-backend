"""
Validacoes de contratos de entrada e saida da API (Pydantic).
Tratamento de tipos e padronizacao do formato de erro corporativo.
"""

from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime
from models import CanalVendaEnum, EstadoPedidoEnum

# Formato uniforme para tratamento de excecoes
class ErroPadronizado(BaseModel):
    error: str
    message: str
    details: list = []
    timestamp: datetime
    path: str

class LoginEntrada(BaseModel):
    email: EmailStr
    senha: str

class TokenSaida(BaseModel):
    accessToken: str
    tokenType: str
    usuario: dict

class SubItemPedidoEntrada(BaseModel):
    produtoId: int
    quantidade: int

class CriarPedidoEntrada(BaseModel):
    unidadeId: int
    canalPedido: CanalVendaEnum # Campo obrigatorio da disciplina
    clienteId: Optional[int] = None
    itens: List[SubItemPedidoEntrada]
    formaPagamento: str

class PedidoResposta(BaseModel):
    pedidoId: int
    unidadeId: int
    canalPedido: CanalVendaEnum
    status: EstadoPedidoEnum
    total: float
    criadoEm: datetime

class ProcessarMockEntrada(BaseModel):
    pedidoId: int
    resultadoMock: str  # "APROVADO" ou "RECUSADO"
    metodo: Optional[str] = "PIX"