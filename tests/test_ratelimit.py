"""登入端點的 Redis 限流測試（fakeredis）。"""


def test_login_rate_limit(client):
    client.post("/users/register", json={
        "name": "RL", "email": "rl@example.com", "password": "pw123456"})
    payload = {"email": "rl@example.com", "password": "pw123456"}

    codes = [client.post("/users/login", json=payload).status_code for _ in range(11)]
    assert codes[:10] == [200] * 10   # 前 10 次（每 IP / 60s）放行
    assert codes[10] == 429            # 第 11 次被限流擋下
