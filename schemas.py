
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

from models import CanalVenda, StatusPedido


class Erro(BaseModel):
    error: str
    message: str
    details: list = Field(default_factory=list)
    timestamp: datetime
    path: str


class Login(BaseModel):
    email: EmailStr
    senha: str


class Token(BaseModel):
    accessToken: str
    tokenType: str
    usuario: dict


class ItemPedido(BaseModel):
    produtoId: int
    quantidade: int = Field(gt=0)


class CriarPedido(BaseModel):
    unidadeId: int
    canalPedido: CanalVenda
    clienteId: int | None = None
    itens: list[ItemPedido]
    formaPagamento: str


class RespostaPedido(BaseModel):
    pedidoId: int
    unidadeId: int
    canalPedido: CanalVenda
    status: StatusPedido
    total: float
    criadoEm: datetime


class PagamentoMock(BaseModel):
    pedidoId: int
    resultadoMock: str
    metodo: str | None = "PIX"
