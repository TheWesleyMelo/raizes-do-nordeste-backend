"""
Modelagem das tabelas do dominio Raizes do Nordeste.
Atende aos requisitos de multicanalidade, isolamento de estoque por unidade e LGPD.
"""

import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Enum as SQLEnum, Text
from sqlalchemy.orm import relationship
from database import BaseModel

class TipoPerfil(str, enum.Enum):
    CLIENTE = "CLIENTE"
    ATENDENTE = "ATENDENTE"
    COZINHA = "COZINHA"
    GERENTE = "GERENTE"

# Enum obrigatorio para multicanalidade
class CanalVendaEnum(str, enum.Enum):
    APP = "APP"
    TOTEM = "TOTEM"
    BALCAO = "BALCAO"
    PICKUP = "PICKUP"
    WEB = "WEB"

class EstadoPedidoEnum(str, enum.Enum):
    AGUARDANDO_PAGAMENTO = "AGUARDANDO_PAGAMENTO"
    EM_PREPARO = "EM_PREPARO"
    PRONTO = "PRONTO"
    FINALIZADO = "FINALIZADO"
    CANCELADO = "CANCELADO"

class EstadoPagamentoEnum(str, enum.Enum):
    APROVADO = "APROVADO"
    RECUSADO = "RECUSADO"

class UsuarioConta(BaseModel):
    __tablename__ = "tb_usuarios"

    id = Column(Integer, primary_key=True, index=True)
    nome_completo = Column(String(120), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    senha_hash = Column(String(255), nullable=False)
    perfil = Column(SQLEnum(TipoPerfil), default=TipoPerfil.CLIENTE)
    # Requisito LGPD: consentimento informado registrado em banco
    aceite_lgpd = Column(Boolean, default=False)
    data_aceite_lgpd = Column(DateTime, default=datetime.utcnow)

class UnidadeFranquia(BaseModel):
    __tablename__ = "tb_unidades"

    id = Column(Integer, primary_key=True, index=True)
    nome_loja = Column(String(100), nullable=False)
    cnpj = Column(String(18), unique=True, nullable=False)
    cidade = Column(String(60), nullable=False)
    uf = Column(String(2), nullable=False)
    cozinha_reduzida = Column(Boolean, default=False)
    ativa = Column(Boolean, default=True)

class CardapioItem(BaseModel):
    __tablename__ = "tb_produtos"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(100), nullable=False)
    categoria = Column(String(50), nullable=False) # Tapioca, Cuscuz, Bebidas
    preco_venda = Column(Float, nullable=False)
    item_sazonal = Column(Boolean, default=False)
    ativo = Column(Boolean, default=True)

class EstoqueLoja(BaseModel):
    __tablename__ = "tb_estoque_loja"

    id = Column(Integer, primary_key=True, index=True)
    unidade_id = Column(Integer, ForeignKey("tb_unidades.id"), nullable=False)
    produto_id = Column(Integer, ForeignKey("tb_produtos.id"), nullable=False)
    saldo_disponivel = Column(Integer, default=0)

class PedidoCentral(BaseModel):
    __tablename__ = "tb_pedidos"

    id = Column(Integer, primary_key=True, index=True)
    unidade_id = Column(Integer, ForeignKey("tb_unidades.id"), nullable=False)
    cliente_id = Column(Integer, ForeignKey("tb_usuarios.id"), nullable=True) # opcional em balcao/totem
    canal_pedido = Column(SQLEnum(CanalVendaEnum), nullable=False) # Requisito multicanal
    status_atual = Column(SQLEnum(EstadoPedidoEnum), default=EstadoPedidoEnum.AGUARDANDO_PAGAMENTO)
    valor_total = Column(Float, default=0.0)
    data_hora_abertura = Column(DateTime, default=datetime.utcnow)

    itens_relacionados = relationship("ItemComprado", back_populates="pedido_pai")
    registro_pagamento = relationship("PagamentoGatewayMock", back_populates="pedido_origem", uselist=False)

class ItemComprado(BaseModel):
    __tablename__ = "tb_itens_pedido"

    id = Column(Integer, primary_key=True, index=True)
    pedido_id = Column(Integer, ForeignKey("tb_pedidos.id"), nullable=False)
    produto_id = Column(Integer, ForeignKey("tb_produtos.id"), nullable=False)
    qtd_solicitada = Column(Integer, nullable=False)
    preco_unitario_gravado = Column(Float, nullable=False)

    pedido_pai = relationship("PedidoCentral", back_populates="itens_relacionados")

class PagamentoGatewayMock(BaseModel):
    __tablename__ = "tb_pagamentos_mock"

    id = Column(Integer, primary_key=True, index=True)
    pedido_id = Column(Integer, ForeignKey("tb_pedidos.id"), unique=True, nullable=False)
    codigo_transacao_gateway = Column(String(64), nullable=False)
    metodo = Column(String(30), default="PIX")
    status_retorno = Column(SQLEnum(EstadoPagamentoEnum), nullable=False)
    payload_resposta = Column(Text, nullable=False)
    data_hora_processamento = Column(DateTime, default=datetime.utcnow)

    pedido_origem = relationship("PedidoCentral", back_populates="registro_pagamento")

class TrilhaAuditoria(BaseModel):
    __tablename__ = "tb_auditoria_sistema"

    id = Column(Integer, primary_key=True, index=True)
    operacao = Column(String(60), nullable=False)
    tabela_alvo = Column(String(40), nullable=False)
    registro_id = Column(Integer, nullable=False)
    detalhes_operacao = Column(Text, nullable=True)
    data_hora = Column(DateTime, default=datetime.utcnow)