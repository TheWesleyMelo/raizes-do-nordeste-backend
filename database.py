
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# arquivo do banco
ARQUIVO_BANCO = "sqlite:///./raizes_nordeste.db"

motor_db = create_engine(
    ARQUIVO_BANCO,
    connect_args={"check_same_thread": False}
)

SessaoLocal = sessionmaker(bind=motor_db, autoflush=False)


class BaseModel(DeclarativeBase):
    pass


# abre a sessao e fecha quando termina
def obter_sessao():
    db = SessaoLocal()
    try:
        yield db
    finally:
        db.close()
