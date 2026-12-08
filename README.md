# Rede Raízes do Nordeste — API Back-End

Solução de Back-End desenvolvida para o Projeto Multidisciplinar, focada no fluxo crítico de vendas multicanal (`APP`, `TOTEM`, `BALCAO`, `PICKUP`, `WEB`), controle de estoque por unidade, integração desacoplada (mock) de pagamentos e trilha de auditoria conforme a LGPD[cite: 20, 21, 24].

## Tecnologias Utilizadas
* **Linguagem:** Python 3.10+
* **Framework Web:** FastAPI (com documentação automática OpenAPI/Swagger)
* **ORM & Banco de Dados:** SQLAlchemy + SQLite (`raizes_nordeste.db`)
* **Validação de Contratos:** Pydantic

## Estrutura do Projeto
* `database.py`: Configuração do motor SQLAlchemy e sessão do banco SQLite.
* `models.py`: Entidades relacionais (`tb_unidades`, `tb_produtos`, `tb_estoque_loja`, `tb_pedidos`, `tb_itens_pedido`, `tb_pagamentos_mock`, `tb_usuarios`, `tb_auditoria_sistema`).
* `schemas.py`: Contratos de entrada/saída (DTOs), enum `CanalVendaEnum` e padrão uniforme de erros.
* `main.py`: Endpoints REST, regras de negócio, gateway mock de pagamento e inicialização de carga (`/seed`).

## Como Executar Localmente

1. **Clonar o repositório e acessar a pasta:**
   ```bash
   git clone <URL_DO_SEU_REPOSITORIO>
   cd raizes-nordeste-backend