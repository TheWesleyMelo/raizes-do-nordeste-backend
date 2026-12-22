
from datetime import datetime, UTC
import json
import uuid

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import BaseModel, motor_db, obter_sessao
import models
import schemas

# cria as tabelas se nao existirem
BaseModel.metadata.create_all(bind=motor_db)

app = FastAPI(title="API Raizes do Nordeste")


def resposta_erro(status, codigo, msg, caminho, detalhes=None):
    if detalhes is None:
        detalhes = []

    return JSONResponse(status_code=status, content={
        "error": codigo,
        "message": msg,
        "details": detalhes,
        "timestamp": datetime.now(UTC).isoformat(),
        "path": caminho
    })


@app.exception_handler(RequestValidationError)
async def erro_validacao(request: Request, exc: RequestValidationError):
    detalhes = []

    for erro in exc.errors():
        partes = []

        for parte in erro["loc"]:
            partes.append(str(parte))

        campo = ".".join(partes)

        detalhes.append({
            "campo": campo,
            "motivo": erro["msg"]
        })

    return resposta_erro(
        422, "DADOS_INVALIDOS", "Parametros invalidos.",
        request.url.path, detalhes
    )


def info_pedido(pedido):
    return {
        "pedidoId": pedido.id,
        "unidadeId": pedido.unidade_id,
        "canalPedido": pedido.canal_pedido,
        "status": pedido.status_atual,
        "total": pedido.valor_total,
        "criadoEm": pedido.data_hora_abertura
    }


def salvar_auditoria(db, operacao, pedido_id, desc):
    db.add(models.Auditoria(
        operacao=operacao,
        tabela_alvo="tb_pedidos",
        registro_id=pedido_id,
        detalhes_operacao=desc
    ))


# cadastra os dados pra teste
@app.post("/seed", tags=["Setup"])
def seed(db: Session = Depends(obter_sessao)):
    loja = db.scalar(select(models.Loja).limit(1))

    if loja:
        return {"status": "ok", "mensagem": "Base ja populada."}

    loja = models.Loja(
        id=1,
        nome_loja="Loja Matriz - Recife Antigo",
        cnpj="12.345.678/0001-99",
        cidade="Recife",
        uf="PE"
    )

    cuscuz = models.Produto(
        id=1,
        titulo="Cuscuz com Carne de Sol e Queijo",
        categoria="Cuscuz",
        preco_venda=26.50
    )

    tapioca = models.Produto(
        id=2,
        titulo="Tapioca Tradicional de Manteiga",
        categoria="Tapioca",
        preco_venda=14.00
    )

    usuario = models.Usuario(
        id=1,
        nome_completo="Joao da Silva",
        email="joao.cliente@exemplo.com",
        senha_hash="senha_segura_123",  # senha de teste sem hash
        aceite_lgpd=True,
        data_aceite_lgpd=models.agora()
    )

    db.add_all([loja, cuscuz, tapioca, usuario])
    db.flush()

    db.add_all([
        models.Estoque(unidade_id=1, produto_id=1, saldo_disponivel=10),
        models.Estoque(unidade_id=1, produto_id=2, saldo_disponivel=0)
    ])

    db.commit()

    return {"status": "ok", "mensagem": "Dados de teste carregados."}


@app.post("/auth/login", response_model=schemas.Token, tags=["Autenticacao"])
def login(dados: schemas.Login, db: Session = Depends(obter_sessao)):
    usuario = db.scalar(
        select(models.Usuario).filter_by(email=dados.email)
    )

    if not usuario or usuario.senha_hash != dados.senha:
        return resposta_erro(
            401, "AUTENTICACAO_FALHOU",
            "Email ou senha invalidos.", "/auth/login"
        )

    # token apenas pra demonstracao
    token = f"bearer-token-id-{usuario.id}"

    return {
        "accessToken": token,
        "tokenType": "Bearer",
        "usuario": {
            "id": usuario.id,
            "nome": usuario.nome_completo,
            "papel": usuario.perfil.value
        }
    }


@app.post("/pedidos", response_model=schemas.RespostaPedido, status_code=201, tags=["Pedidos"])
def criar_pedido(dados: schemas.CriarPedido, db: Session = Depends(obter_sessao)):
    loja = db.get(models.Loja, dados.unidadeId)

    if not loja:
        return resposta_erro(
            404, "UNIDADE_INEXISTENTE",
            "Unidade nao encontrada.", "/pedidos"
        )

    if not dados.itens:
        return resposta_erro(
            400, "PEDIDO_SEM_ITENS",
            "Informe ao menos um item.", "/pedidos"
        )

    pedido = models.Pedido(
        unidade_id=dados.unidadeId,
        cliente_id=dados.clienteId,
        canal_pedido=dados.canalPedido,
        valor_total=0
    )

    db.add(pedido)
    db.flush()

    total = 0.0

    # confere os produtos e o estoque da loja
    for item in dados.itens:
        prod = db.get(models.Produto, item.produtoId)

        if not prod or not prod.ativo:
            db.rollback()

            return resposta_erro(
                404, "ITEM_NAO_ENCONTRADO",
                f"Produto {item.produtoId} nao encontrado.",
                "/pedidos"
            )

        busca = select(models.Estoque).filter_by(
            unidade_id=dados.unidadeId,
            produto_id=item.produtoId
        )

        estoque = db.scalar(busca)

        if estoque:
            saldo = estoque.saldo_disponivel
        else:
            saldo = 0

        qtd = item.quantidade

        if not estoque or saldo < qtd:
            db.rollback()

            return resposta_erro(
                409, "SALDO_ESTOQUE_INDISPONIVEL",
                f"Estoque insuficiente para '{prod.titulo}'.",
                "/pedidos",
                [{"produtoId": item.produtoId, "saldoAtual": saldo}]
            )

        estoque.saldo_disponivel = saldo - qtd

        valor = prod.preco_venda * qtd
        total = total + valor

        db.add(models.ItemPedido(
            pedido_id=pedido.id,
            produto_id=item.produtoId,
            qtd_solicitada=qtd,
            preco_unitario_gravado=prod.preco_venda
        ))

        # atualiza antes de conferir o proximo item
        db.flush()

    pedido.valor_total = round(total, 2)

    desc = f"Canal: {dados.canalPedido.value} | Total: R${pedido.valor_total:.2f}"

    salvar_auditoria(db, "CRIACAO_PEDIDO", pedido.id, desc)

    db.commit()
    db.refresh(pedido)

    return info_pedido(pedido)


@app.get("/pedidos", response_model=list[schemas.RespostaPedido], tags=["Pedidos"])
def listar_pedidos(
    canalPedido: models.CanalVenda | None = None,
    db: Session = Depends(obter_sessao)
):
    busca = select(models.Pedido)

    # filtra pelo canal de venda
    if canalPedido:
        busca = busca.filter_by(canal_pedido=canalPedido)

    resultado = []

    for pedido in db.scalars(busca).all():
        resultado.append(info_pedido(pedido))

    return resultado


# devolve os itens pro estoque
def devolver_estoque(db, pedido):
    for item in pedido.itens:
        estoque = db.scalar(
            select(models.Estoque).filter_by(
                unidade_id=pedido.unidade_id,
                produto_id=item.produto_id
            )
        )

        if estoque:
            estoque.saldo_disponivel += item.qtd_solicitada
            db.flush()


@app.post("/pagamentos/mock", tags=["Pagamentos"])
def pagar_mock(dados: schemas.PagamentoMock, db: Session = Depends(obter_sessao)):
    pedido = db.get(models.Pedido, dados.pedidoId)

    if not pedido:
        return resposta_erro(
            404, "PEDIDO_INEXISTENTE",
            "Pedido nao encontrado.", "/pagamentos/mock"
        )

    if pedido.pagamento:
        return resposta_erro(
            409, "PAGAMENTO_JA_PROCESSADO",
            "Pagamento ja registrado.", "/pagamentos/mock"
        )

    if pedido.status_atual != models.StatusPedido.AGUARDANDO_PAGAMENTO:
        return resposta_erro(
            409, "PEDIDO_NAO_PODE_SER_PAGO",
            "Pedido fora do estado de pagamento.", "/pagamentos/mock"
        )

    resultado = dados.resultadoMock.strip().upper()

    if resultado in ["APROVAR", "APROVADO"]:
        aprovado = True

    elif resultado in ["RECUSAR", "RECUSADO"]:
        aprovado = False

    else:
        return resposta_erro(
            422, "DADOS_INVALIDOS",
            "Informe APROVADO ou RECUSADO.", "/pagamentos/mock"
        )

    tid = str(uuid.uuid4())

    if aprovado:
        pedido.status_atual = models.StatusPedido.EM_PREPARO
        status_pag = models.StatusPagamento.APROVADO
    else:
        pedido.status_atual = models.StatusPedido.CANCELADO
        status_pag = models.StatusPagamento.RECUSADO

        devolver_estoque(db, pedido)

    resposta = json.dumps({
        "gatewayStatus": status_pag.value,
        "tid": tid
    })

    db.add(models.Pagamento(
        pedido_id=pedido.id,
        codigo_transacao_gateway=tid,
        metodo=dados.metodo,
        status_retorno=status_pag,
        payload_resposta=resposta
    ))

    desc = f"Status: {pedido.status_atual.value} (mock)"

    salvar_auditoria(db, "STATUS_PAGAMENTO", pedido.id, desc)

    db.commit()

    if not aprovado:
        return resposta_erro(
            400, "TRANSACAO_NEGADA",
            "Pagamento recusado.", "/pagamentos/mock",
            [{"tid": tid}]
        )

    return {
        "status": "sucesso",
        "pedidoId": pedido.id,
        "novoStatus": pedido.status_atual.value,
        "tid": tid
    }
