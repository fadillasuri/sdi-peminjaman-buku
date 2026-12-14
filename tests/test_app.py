# Cakupan minimum: transaksi sukses, input tidak valid, satu aturan bisnis, smoke test.


def borrow(client, book_id=1, borrower="Siti"):
    return client.post("/loans", json={"book_id": book_id, "borrower": borrower})


def test_borrow_success(client):
    r = borrow(client)
    assert r.status_code == 201
    assert r.json["status"] == "active"
    assert r.json["request_id"]
    assert r.headers["X-Request-ID"] == r.json["request_id"]


def test_borrow_invalid_borrower(client):
    r = borrow(client, borrower="   ")
    assert r.status_code == 400
    assert r.json["error"] == "borrower_invalid"


def test_borrow_invalid_book_id(client):
    r = client.post("/loans", json={"book_id": "abc", "borrower": "Budi"})
    assert r.status_code == 400
    assert r.json["error"] == "book_id_invalid"


def test_borrow_unknown_book(client):
    assert borrow(client, book_id=9999).status_code == 404


def test_business_rule_out_of_stock(client):
    # Buku id 4 memiliki stok 1 pada data seed.
    assert borrow(client, book_id=4, borrower="A").status_code == 201
    r = borrow(client, book_id=4, borrower="B")
    assert r.status_code == 409
    assert r.json["error"] == "out_of_stock"


def test_return_flow_restores_stock(client):
    loan_id = borrow(client, book_id=4).json["id"]
    assert client.post(f"/loans/{loan_id}/return", json={}).status_code == 200
    assert client.post(f"/loans/{loan_id}/return", json={}).status_code == 409
    assert borrow(client, book_id=4, borrower="Lain").status_code == 201


def test_summary_counts(client):
    first = borrow(client, book_id=1).json["id"]
    borrow(client, book_id=2)
    client.post(f"/loans/{first}/return", json={})
    s = client.get("/api/summary").json
    assert s["judul"] == 8
    assert s["pinjaman_aktif"] == 1
    assert s["sudah_kembali"] == 1
    assert s["stok_tersedia"] == s["stok_total"] - 1


def test_html_pages_render(client):
    for path in ("/", "/loans", "/summary"):
        assert client.get(path).status_code == 200


def test_smoke_health_ready_version(client):
    assert client.get("/health").json["status"] == "ok"
    assert client.get("/ready").json["status"] == "ready"
    v = client.get("/version").json
    assert v["version"] == "1.0.0" and v["commit"] == "abc1234"


def test_form_flow_shows_notice_and_status(client):
    r = client.post("/loans", data={"book_id": "1", "borrower": "Rina"})
    assert r.status_code == 303 and "notice=borrowed" in r.headers["Location"]
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "Buku berhasil dipinjam." in page and "Rina" in page


def test_form_error_is_shown_in_page(client):
    r = client.post("/loans", data={"book_id": "1", "borrower": " "})
    assert r.status_code == 400
    assert "Nama peminjam wajib diisi" in r.get_data(as_text=True)


def test_static_css_served(client):
    assert client.get("/static/style.css").status_code == 200


def test_sengaja_gagal():
    assert 1 == 2, 'simulasi tes gagal untuk demo CI'

