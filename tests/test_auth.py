"""使用者註冊 / 登入流程的測試。"""


def test_register_success(client):
    res = client.post("/users/register", json={
        "name": "Alice", "email": "alice@example.com", "password": "secret123",
    })
    assert res.status_code == 200
    assert res.json()["message"] == "註冊成功"


def test_register_duplicate_email(client):
    payload = {"name": "Bob", "email": "bob@example.com", "password": "secret123"}
    assert client.post("/users/register", json=payload).status_code == 200
    # 第二次用同 email 應被擋下
    res = client.post("/users/register", json=payload)
    assert res.status_code == 400


def test_register_invalid_email(client):
    res = client.post("/users/register", json={
        "name": "X", "email": "not-an-email", "password": "secret123",
    })
    # Pydantic EmailStr 驗證失敗 → 422
    assert res.status_code == 422


def test_login_success_returns_token(client):
    client.post("/users/register", json={
        "name": "Carol", "email": "carol@example.com", "password": "secret123",
    })
    res = client.post("/users/login", json={
        "email": "carol@example.com", "password": "secret123",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "carol@example.com"


def test_login_wrong_password(client):
    client.post("/users/register", json={
        "name": "Dave", "email": "dave@example.com", "password": "secret123",
    })
    res = client.post("/users/login", json={
        "email": "dave@example.com", "password": "WRONG",
    })
    assert res.status_code == 400


def test_login_nonexistent_user(client):
    res = client.post("/users/login", json={
        "email": "ghost@example.com", "password": "whatever",
    })
    assert res.status_code == 400


def test_password_is_hashed_not_plaintext(client):
    """密碼絕不應以明碼存進資料庫。"""
    from tests.conftest import TestingSessionLocal
    from models import User
    client.post("/users/register", json={
        "name": "Eve", "email": "eve@example.com", "password": "plaintextpw",
    })
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "eve@example.com").first()
    db.close()
    assert user is not None
    assert user.password != "plaintextpw"      # 不是明碼
    assert user.password.startswith("$2")       # bcrypt 雜湊特徵
