"""書籤 CRUD 與權限的測試。"""

SAMPLE = {
    "article_id": 100,
    "title": "測試文章",
    "description": "desc",
    "url": "https://example.com/a",
    "author_name": "Author",
    "reading_time": 5,
}


def test_get_bookmarks_requires_auth(client):
    # 沒帶 Authorization header → 缺必要 header → 422
    assert client.get("/bookmarks").status_code == 422


def test_get_bookmarks_rejects_bad_token(client):
    res = client.get("/bookmarks", headers={"Authorization": "Bearer not-a-real-token"})
    assert res.status_code == 401


def test_add_and_list_bookmark(client, auth_headers):
    add = client.post("/bookmarks", json=SAMPLE, headers=auth_headers)
    assert add.status_code == 200
    assert add.json()["article_id"] == 100

    listed = client.get("/bookmarks", headers=auth_headers)
    assert listed.status_code == 200
    data = listed.json()
    assert len(data) == 1
    assert data[0]["title"] == "測試文章"


def test_duplicate_bookmark_rejected(client, auth_headers):
    client.post("/bookmarks", json=SAMPLE, headers=auth_headers)
    dup = client.post("/bookmarks", json=SAMPLE, headers=auth_headers)
    assert dup.status_code == 400


def test_delete_bookmark(client, auth_headers):
    client.post("/bookmarks", json=SAMPLE, headers=auth_headers)
    res = client.delete(f"/bookmarks/{SAMPLE['article_id']}", headers=auth_headers)
    assert res.status_code == 200
    # 刪除後列表應為空
    assert client.get("/bookmarks", headers=auth_headers).json() == []


def test_delete_nonexistent_bookmark(client, auth_headers):
    res = client.delete("/bookmarks/99999", headers=auth_headers)
    assert res.status_code == 404


def test_users_only_see_their_own_bookmarks(client, auth_headers):
    # 使用者 A 加一個書籤
    client.post("/bookmarks", json=SAMPLE, headers=auth_headers)

    # 使用者 B 註冊登入後，列表應為空（資料隔離）
    client.post("/users/register", json={
        "name": "Other", "email": "other@example.com", "password": "pw123456",
    })
    token_b = client.post("/users/login", json={
        "email": "other@example.com", "password": "pw123456",
    }).json()["access_token"]
    res = client.get("/bookmarks", headers={"Authorization": f"Bearer {token_b}"})
    assert res.status_code == 200
    assert res.json() == []


def test_cache_returns_consistent_data_after_write(client, auth_headers):
    """新增後立即讀取應看到資料（驗證寫入有讓快取失效）。"""
    client.post("/bookmarks", json=SAMPLE, headers=auth_headers)
    first = client.get("/bookmarks", headers=auth_headers).json()   # miss → 回填快取
    second = client.get("/bookmarks", headers=auth_headers).json()  # 命中快取
    assert first == second
    assert len(second) == 1


def test_pagination(client, auth_headers):
    # 加入 3 個書籤
    for i in range(3):
        item = dict(SAMPLE, article_id=200 + i, title=f"文章{i}")
        assert client.post("/bookmarks", json=item, headers=auth_headers).status_code == 200

    # limit=2 → 回 2 筆
    page1 = client.get("/bookmarks?limit=2&offset=0", headers=auth_headers).json()
    assert len(page1) == 2
    # offset=2 → 剩 1 筆
    page2 = client.get("/bookmarks?limit=2&offset=2", headers=auth_headers).json()
    assert len(page2) == 1


def test_pagination_invalid_params_rejected(client, auth_headers):
    # limit 超過上限 / 負數 offset 應被 422 擋下
    assert client.get("/bookmarks?limit=999", headers=auth_headers).status_code == 422
    assert client.get("/bookmarks?offset=-1", headers=auth_headers).status_code == 422
