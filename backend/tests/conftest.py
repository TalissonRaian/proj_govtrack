import pytest


@pytest.fixture(scope="session")
def client():
    """Um único TestClient por sessão: o pool de conexões da API só pode ser aberto uma vez."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
