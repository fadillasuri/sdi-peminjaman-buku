
# Cakupan pengujian:
# 1. Transaksi peminjaman berhasil
# 2. Validasi input tidak valid
# 3. Aturan bisnis stok buku
# 4. Proses pengembalian dan pemulihan stok
# 5. Perhitungan dashboard
# 6. Smoke test halaman dan endpoint
# 7. Notifikasi flash hanya muncul satu kali


def borrow(client, book_id=1, borrower="Siti"):
    return client.post(
        "/loans",
        json={
            "book_id": book_id,
            "borrower": borrower
        }
    )


# ==========================================
# TEST PEMINJAMAN
# ==========================================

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
    r = client.post(
        "/loans",
        json={
            "book_id": "abc",
            "borrower": "Budi"
        }
    )

    assert r.status_code == 400
    assert r.json["error"] == "book_id_invalid"


def test_borrow_unknown_book(client):
    r = borrow(client, book_id=9999)

    assert r.status_code == 404


# ==========================================
# TEST ATURAN BISNIS STOK
# ==========================================

def test_business_rule_out_of_stock(client):
    # Buku id 4 memiliki stok 1 pada data seed.
    first = borrow(client, book_id=4, borrower="A")

    assert first.status_code == 201

    second = borrow(client, book_id=4, borrower="B")

    assert second.status_code == 409
    assert second.json["error"] == "out_of_stock"


# ==========================================
# TEST PENGEMBALIAN
# ==========================================

def test_return_flow_restores_stock(client):
    loan_id = borrow(client, book_id=4).json["id"]

    returned = client.post(
        f"/loans/{loan_id}/return",
        json={}
    )

    assert returned.status_code == 200
    assert returned.json["status"] == "returned"

    # Transaksi yang sama tidak boleh dikembalikan dua kali.
    duplicate = client.post(
        f"/loans/{loan_id}/return",
        json={}
    )

    assert duplicate.status_code == 409

    # Stok kembali tersedia setelah pengembalian.
    another_loan = borrow(
        client,
        book_id=4,
        borrower="Lain"
    )

    assert another_loan.status_code == 201


# ==========================================
# TEST DASHBOARD
# ==========================================

def test_summary_counts(client):
    first = borrow(client, book_id=1).json["id"]

    borrow(client, book_id=2)

    client.post(
        f"/loans/{first}/return",
        json={}
    )

    s = client.get("/api/summary").json

    assert s["judul"] == 8
    assert s["pinjaman_aktif"] == 1
    assert s["sudah_kembali"] == 1
    assert s["stok_tersedia"] == s["stok_total"] - 1


# ==========================================
# TEST HALAMAN HTML
# ==========================================

def test_html_pages_render(client):
    for path in ("/", "/loans", "/summary"):
        r = client.get(path)

        assert r.status_code == 200


# ==========================================
# TEST ENDPOINT OPERASIONAL
# ==========================================

def test_smoke_health_ready_version(client):
    health = client.get("/health")
    ready = client.get("/ready")
    version = client.get("/version")

    assert health.json["status"] == "ok"
    assert ready.json["status"] == "ready"

    assert health.json["request_id"]
    assert ready.json["request_id"]

    assert version.json["version"] == "1.0.0"
    assert version.json["commit"] == "abc1234"


# ==========================================
# TEST NOTIFIKASI PEMINJAMAN
# ==========================================

def test_form_flow_shows_notice_once(client):
    r = client.post(
        "/loans",
        data={
            "book_id": "1",
            "borrower": "Rina"
        }
    )

    assert r.status_code == 303
    assert r.headers["Location"].endswith("/loans")
    assert "notice=" not in r.headers["Location"]

    # Notifikasi muncul setelah redirect.
    page = client.get("/loans").get_data(as_text=True)

    assert "Buku berhasil dipinjam." in page
    assert "Rina" in page

    # Setelah refresh, notifikasi tidak muncul lagi.
    refreshed_page = client.get("/loans").get_data(as_text=True)

    assert "Buku berhasil dipinjam." not in refreshed_page


# ==========================================
# TEST NOTIFIKASI PENGEMBALIAN
# ==========================================

def test_return_form_shows_notice_once(client):
    # Buat transaksi melalui API agar mendapatkan ID.
    borrowed = borrow(
        client,
        book_id=1,
        borrower="Rina"
    )

    assert borrowed.status_code == 201

    loan_id = borrowed.json["id"]

    # Pengembalian menggunakan form HTML.
    returned = client.post(
        f"/loans/{loan_id}/return",
        data={}
    )

    assert returned.status_code == 303
    assert returned.headers["Location"].endswith("/loans")
    assert "notice=" not in returned.headers["Location"]

    # Notifikasi pengembalian muncul satu kali.
    page = client.get("/loans").get_data(as_text=True)

    assert "Buku berhasil dikembalikan." in page

    # Setelah refresh, notifikasi sudah hilang.
    refreshed_page = client.get("/loans").get_data(as_text=True)

    assert "Buku berhasil dikembalikan." not in refreshed_page


# ==========================================
# TEST VALIDASI FORM HTML
# ==========================================

def test_form_error_is_shown_in_page(client):
    r = client.post(
        "/loans",
        data={
            "book_id": "1",
            "borrower": " "
        }
    )

    assert r.status_code == 400
    assert "Nama peminjam wajib diisi" in r.get_data(as_text=True)


# ==========================================
# TEST FILE CSS
# ==========================================

def test_static_css_served(client):
    r = client.get("/static/style.css")

    assert r.status_code == 200
