"""
Configuracao de conexao com o banco de dados SQLite local.
Projeto Multidisciplinar - Trilha Back-End
Rede Raizes do Nordeste
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Persistencia local via arquivo para facilitar a execucao pelo avaliador
ARQUIVO_BANCO = "sqlite:///./raizes_nordeste.db"

motor_db = create_engine(
    ARQUIVO_BANCO, 
    connect_args={"check_same_thread": False}
)

SessaoLocal = sessionmaker(autocommit=False, autoflush=False, bind=motor_db)

BaseModel = declarative_base()

def obter_sessao():
    db = SessaoLocal()
    try:
        yield db
    finally:
        db.close()