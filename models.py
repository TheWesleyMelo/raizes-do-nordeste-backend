
import enum
from datetime import datetime, UTC

from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    DateTime, ForeignKey, Enum, Text
)
from sqlalchemy.orm import relationship

from database import BaseModel


# guarda a data em UTC no formato do SQLite
def agora():
    return datetime.now(UTC).replace(tzinfo=None)


class Perfil(str, enum.Enum):
    CLIENTE = "CLIENTE"
    ATENDENTE = "ATENDENTE"
    COZINHA = "COZINHA"
    GERENTE = "GERENTE"


class CanalVenda(str, enum.Enum):
    APP = "APP"
    TOTEM = "TOTEM"
    BALCAO = "BALCAO"
    PICKUP = "PICKUP"
    WEB = "WEB"


class StatusPedido(str, enum.Enum):
    AGUARDANDO_PAGAMENTO = "AGUARDANDO_PAGAMENTO"
    EM_PREPARO = "EM_PREPARO"
    PRONTO = "PRONTO"
    FINALIZADO = "FINALIZADO"
    CANCELADO = "CANCELADO"


class StatusPagamento(str, enum.Enum):
    APROVADO = "APROVADO"
    RECUSADO = "RECUSADO"


class Usuario(BaseModel):
    __tablename__ = "tb_usuarios"

    id = Column(Integer, primary_key=True)
    nome_completo = Column(String(120), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    senha_hash = Column(String(255), nullable=False)
    perfil = Column(Enum(Perfil), default=Perfil.CLIENTE)
    aceite_lgpd = Column(Boolean, default=False)
    data_aceite_lgpd = Column(DateTime)


class Loja(BaseModel):
    __tablename__ = "tb_unidades"

    id = Column(Integer, primary_key=True)
    nome_loja = Column(String(100), nullable=False)
    cnpj = Column(String(18), unique=True, nullable=False)
    cidade = Column(String(60), nullable=False)
    uf = Column(String(2), nullable=False)
    cozinha_reduzida = Column(Boolean, default=False)
    ativa = Column(Boolean, default=True)


class Produto(BaseModel):
    __tablename__ = "tb_produtos"

    id = Column(Integer, primary_key=True)
    titulo = Column(String(100), nullable=False)
    categoria = Column(String(50), nullable=False)
    preco_venda = Column(Float, nullable=False)
    item_sazonal = Column(Boolean, default=False)
    ativo = Column(Boolean, default=True)


# cada loja tem seu proprio estoque
class Estoque(BaseModel):
    __tablename__ = "tb_estoque_loja"

    id = Column(Integer, primary_key=True)
    unidade_id = Column(Integer, ForeignKey("tb_unidades.id"), nullable=False)
    produto_id = Column(Integer, ForeignKey("tb_produtos.id"), nullable=False)
    saldo_disponivel = Column(Integer, default=0)


class Pedido(BaseModel):
    __tablename__ = "tb_pedidos"

    id = Column(Integer, primary_key=True)
    unidade_id = Column(Integer, ForeignKey("tb_unidades.id"), nullable=False)
    cliente_id = Column(Integer, ForeignKey("tb_usuarios.id"), nullable=True)
    canal_pedido = Column(Enum(CanalVenda), nullable=False)
    status_atual = Column(Enum(StatusPedido), default=StatusPedido.AGUARDANDO_PAGAMENTO)
    valor_total = Column(Float, default=0.0)
    data_hora_abertura = Column(DateTime, default=agora)

    itens = relationship("ItemPedido", back_populates="pedido")
    pagamento = relationship("Pagamento", back_populates="pedido", uselist=False)


class ItemPedido(BaseModel):
    __tablename__ = "tb_itens_pedido"

    id = Column(Integer, primary_key=True)
    pedido_id = Column(Integer, ForeignKey("tb_pedidos.id"), nullable=False)
    produto_id = Column(Integer, ForeignKey("tb_produtos.id"), nullable=False)
    qtd_solicitada = Column(Integer, nullable=False)
    preco_unitario_gravado = Column(Float, nullable=False)

    pedido = relationship("Pedido", back_populates="itens")


class Pagamento(BaseModel):
    __tablename__ = "tb_pagamentos_mock"

    id = Column(Integer, primary_key=True)
    pedido_id = Column(Integer, ForeignKey("tb_pedidos.id"), unique=True, nullable=False)
    codigo_transacao_gateway = Column(String(64), nullable=False)
    metodo = Column(String(30), default="PIX")
    status_retorno = Column(Enum(StatusPagamento), nullable=False)
    payload_resposta = Column(Text, nullable=False)
    data_hora_processamento = Column(DateTime, default=agora)

    pedido = relationship("Pedido", back_populates="pagamento")


class Auditoria(BaseModel):
    __tablename__ = "tb_auditoria_sistema"

    id = Column(Integer, primary_key=True)
    operacao = Column(String(60), nullable=False)
    tabela_alvo = Column(String(40), nullable=False)
    registro_id = Column(Integer, nullable=False)
    detalhes_operacao = Column(Text, nullable=True)
    data_hora = Column(DateTime, default=agora)
