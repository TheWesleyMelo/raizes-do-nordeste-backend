"""
API Central da Rede Raizes do Nordeste.
Ponto de entrada REST, documentacao automatica Swagger e roteamento de pedidos.
"""

from fastapi import FastAPI, Depends, status, Request, Query
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import uuid
import json

from database import motor_db, BaseModel, obter_sessao
import models
import schemas

# Inicializa as tabelas na base SQLite
BaseModel.metadata.create_all(bind=motor_db)

app = FastAPI(
    title="Rede Raizes do Nordeste - Sistema Central de Vendas",
    description="API REST corporativa responsavel pelo processamento multicanal de pedidos e integracao externa.",
    version="1.1.0"
)

# Padronizacao de erros de schema (422) conforme solicitado no roteiro
@app.exception_handler(RequestValidationError)
async def capturar_erro_validacao(request: Request, exc: RequestValidationError):
    falhas = [{"campo": ".".join(str(item) for item in erro["loc"]), "motivo": erro["msg"]} for erro in exc.errors()]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "DADOS_INVALIDOS",
            "message": "Falha na validacao dos parametros enviados.",
            "details": falhas,
            "timestamp": datetime.utcnow().isoformat(),
            "path": request.url.path
        }
    )

# Rota para injetar os dados de demonstracao solicitados no estudo de caso
@app.post("/seed", tags=["Ambiente & Carga Inicial"])
def popular_dados_iniciais(db: Session = Depends(obter_sessao)):
    if not db.query(models.UnidadeFranquia).first():
        # Cria unidade exemplo
        loja = models.UnidadeFranquia(
            id=1, 
            nome_loja="Loja Matriz - Recife Antigo", 
            cnpj="12.345.678/0001-99", 
            cidade="Recife", 
            uf="PE", 
            cozinha_reduzida=False
        )
        db.add(loja)

        # Itens tradicionais do cardapio
        p1 = models.CardapioItem(id=1, titulo="Cuscuz com Carne de Sol e Queijo", categoria="Cuscuz", preco_venda=26.50)
        p2 = models.CardapioItem(id=2, titulo="Tapioca Tradicional de Manteiga", categoria="Tapioca", preco_venda=14.00)
        db.add_all([p1, p2])
        db.commit()

        # Estoque: item 1 com saldo e item 2 esgotado para validar teste negativo (409)
        est1 = models.EstoqueLoja(unidade_id=1, produto_id=1, saldo_disponivel=10)
        est2 = models.EstoqueLoja(unidade_id=1, produto_id=2, saldo_disponivel=0)

        # Usuario cadastrado com aceite LGPD registrado
        user = models.UsuarioConta(
            id=1,
            nome_completo="Joao da Silva",
            email="joao.cliente@exemplo.com",
            senha_hash="senha_segura_123",
            perfil=models.TipoPerfil.CLIENTE,
            aceite_lgpd=True
        )
        db.add_all([est1, est2, user])
        db.commit()

    return {"status": "ok", "mensagem": "Dados de teste carregados com sucesso."}

# Autenticacao
@app.post("/auth/login", response_model=schemas.TokenSaida, tags=["Seguranca"])
def realizar_login(dados: schemas.LoginEntrada, request: Request, db: Session = Depends(obter_sessao)):
    usuario = db.query(models.UsuarioConta).filter(models.UsuarioConta.email == dados.email).first()
    
    if not usuario or usuario.senha_hash != dados.senha:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={
                "error": "AUTENTICACAO_FALHOU",
                "message": "Credenciais incorretas ou usuario inexistente.",
                "details": [],
                "timestamp": datetime.utcnow().isoformat(),
                "path": request.url.path
            }
        )

    return {
        "accessToken": f"bearer-token-simulado-id-{usuario.id}",
        "tokenType": "Bearer",
        "usuario": {
            "id": usuario.id,
            "nome": usuario.nome_completo,
            "papel": usuario.perfil.value
        }
    }

# Criacao de Pedido - Fluxo Principal
@app.post("/pedidos", response_model=schemas.PedidoResposta, status_code=status.HTTP_201_CREATED, tags=["Vendas & Pedidos"])
def abrir_novo_pedido(pedido_in: schemas.CriarPedidoEntrada, request: Request, db: Session = Depends(obter_sessao)):
    # 1. Validar filial
    unidade = db.query(models.UnidadeFranquia).filter(models.UnidadeFranquia.id == pedido_in.unidadeId).first()
    if not unidade:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "error": "UNIDADE_INEXISTENTE",
                "message": f"A filial ID {pedido_in.unidadeId} nao foi localizada.",
                "details": [],
                "timestamp": datetime.utcnow().isoformat(),
                "path": request.url.path
            }
        )

    valor_acumulado = 0.0
    buffer_itens = []

    # 2. Validar cada item e seu saldo especifico na loja
    for subitem in pedido_in.itens:
        prod = db.query(models.CardapioItem).filter(models.CardapioItem.id == subitem.produtoId).first()
        if not prod:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={
                    "error": "ITEM_NAO_ENCONTRADO",
                    "message": f"Item de cardapio ID {subitem.produtoId} nao cadastrado.",
                    "details": [],
                    "timestamp": datetime.utcnow().isoformat(),
                    "path": request.url.path
                }
            )

        estoque = db.query(models.EstoqueLoja).filter(
            models.EstoqueLoja.unidade_id == pedido_in.unidadeId,
            models.EstoqueLoja.produto_id == subitem.produtoId
        ).first()

        if not estoque or estoque.saldo_disponivel < subitem.quantidade:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={
                    "error": "SALDO_ESTOQUE_INDISPONIVEL",
                    "message": f"O produto '{prod.titulo}' nao possui estoque para atender o pedido.",
                    "details": [{"produtoId": subitem.produtoId, "saldoAtual": estoque.saldo_disponivel if estoque else 0}],
                    "timestamp": datetime.utcnow().isoformat(),
                    "path": request.url.path
                }
            )

        valor_acumulado += prod.preco_venda * subitem.quantidade
        buffer_itens.append((subitem, prod.preco_venda))

    # 3. Gravar cabecalho do pedido
    pedido_banco = models.PedidoCentral(
        unidade_id=pedido_in.unidadeId,
        cliente_id=pedido_in.clienteId,
        canal_pedido=pedido_in.canalPedido,
        status_atual=models.EstadoPedidoEnum.AGUARDANDO_PAGAMENTO,
        valor_total=round(valor_acumulado, 2)
    )
    db.add(pedido_banco)
    db.commit()
    db.refresh(pedido_banco)

    # 4. Gravar linhas de itens
    for item_solicitado, preco_unit in buffer_itens:
        db_item = models.ItemComprado(
            pedido_id=pedido_banco.id,
            produto_id=item_solicitado.produtoId,
            qtd_solicitada=item_solicitado.quantidade,
            preco_unitario_gravado=preco_unit
        )
        db.add(db_item)

    # 5. Auditoria de criacao
    auditoria = models.TrilhaAuditoria(
        operacao="CRIACAO_DE_PEDIDO",
        tabela_alvo="tb_pedidos",
        registro_id=pedido_banco.id,
        detalhes_operacao=f"Origem: {pedido_in.canalPedido.value} | Total: R${valor_acumulado:.2f}"
    )
    db.add(auditoria)
    db.commit()

    return {
        "pedidoId": pedido_banco.id,
        "unidadeId": pedido_banco.unidade_id,
        "canalPedido": pedido_banco.canal_pedido,
        "status": pedido_banco.status_atual,
        "total": pedido_banco.valor_total,
        "criadoEm": pedido_banco.data_hora_abertura
    }

# Listagem com filtro por canalPedido (Devolvendo schema tipado)
@app.get("/pedidos", response_model=List[schemas.PedidoResposta], tags=["Vendas & Pedidos"])
def buscar_pedidos(canalPedido: Optional[models.CanalVendaEnum] = Query(None), db: Session = Depends(obter_sessao)):
    consulta = db.query(models.PedidoCentral)
    if canalPedido:
        consulta = consulta.filter(models.PedidoCentral.canal_pedido == canalPedido)
    
    pedidos = consulta.all()
    return [
        {
            "pedidoId": p.id,
            "unidadeId": p.unidade_id,
            "canalPedido": p.canal_pedido,
            "status": p.status_atual,
            "total": p.valor_total,
            "criadoEm": p.data_hora_abertura
        }
        for p in pedidos
    ]

# Gateway Mock Desacoplado
@app.post("/pagamentos/mock", tags=["Integracoes Externas"])
def simular_gateway_pagamento(dados: schemas.ProcessarMockEntrada, request: Request, db: Session = Depends(obter_sessao)):
    pedido = db.query(models.PedidoCentral).filter(models.PedidoCentral.id == dados.pedidoId).first()
    if not pedido:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "error": "PEDIDO_INEXISTENTE",
                "message": "Nao ha registro de pedido para o ID informado.",
                "details": [],
                "timestamp": datetime.utcnow().isoformat(),
                "path": request.url.path
            }
        )

    transacao_codigo = str(uuid.uuid4())
    aprovou = dados.resultadoMock.upper() == "APROVAR"

    if aprovou:
        pedido.status_atual = models.EstadoPedidoEnum.EM_PREPARO
        retorno_status = models.EstadoPagamentoEnum.APROVADO
    else:
        pedido.status_atual = models.EstadoPedidoEnum.CANCELADO
        retorno_status = models.EstadoPagamentoEnum.RECUSADO

    registro_mock = models.PagamentoGatewayMock(
        pedido_id=pedido.id,
        codigo_transacao_gateway=transacao_codigo,
        metodo=dados.metodo,
        status_retorno=retorno_status,
        payload_resposta=json.dumps({"gatewayStatus": retorno_status.value, "tid": transacao_codigo})
    )
    db.add(registro_mock)

    log_auditoria = models.TrilhaAuditoria(
        operacao="ATUALIZACAO_STATUS_PAGAMENTO",
        tabela_alvo="tb_pedidos",
        registro_id=pedido.id,
        detalhes_operacao=f"Status alterado para {pedido.status_atual.value} via gateway mock."
    )
    db.add(log_auditoria)
    db.commit()

    if not aprovou:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "error": "TRANSACAO_NEGADA",
                "message": "A adquirente de pagamento recusou a operacao.",
                "details": [{"tid": transacao_codigo}],
                "timestamp": datetime.utcnow().isoformat(),
                "path": request.url.path
            }
        )

    return {
        "status": "sucesso",
        "pedidoId": pedido.id,
        "novoStatus": pedido.status_atual.value,
        "tid": transacao_codigo
    }