import os
import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    stock_total INTEGER NOT NULL CHECK (stock_total >= 0)
);
CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books(id),
    borrower TEXT NOT NULL,
    borrowed_at TEXT NOT NULL,
    returned_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('active', 'returned'))
);
"""

# Data sintetis (bukan data pengguna nyata)
SEED_BOOKS = [
    ("Dasar Pemrograman Python", "A. Pratama", 3),
    ("Jaringan Komputer Praktis", "B. Santoso", 2),
    ("Basis Data untuk Pemula", "C. Wijaya", 2),
    ("Keamanan Informasi Modern", "D. Lestari", 1),
    ("Rekayasa Perangkat Lunak", "E. Kurniawan", 3),
    ("Algoritma dan Struktur Data", "F. Hidayat", 2),
    ("Pengantar DevOps", "G. Nugroho", 2),
    ("Sistem Operasi Linux", "H. Permata", 1),
]


class BusinessError(Exception):
    def __init__(self, code, message, status):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect(path):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = _connect(current_app.config["DB_PATH"])
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    conn = _connect(current_app.config["DB_PATH"])
    try:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO books (title, author, stock_total) VALUES (?, ?, ?)",
                SEED_BOOKS,
            )
    finally:
        conn.close()


def init_app(app):
    app.teardown_appcontext(close_db)


def list_books():
    return get_db().execute(
        """
        SELECT b.id, b.title, b.author, b.stock_total,
               b.stock_total - COALESCE(SUM(CASE WHEN l.status = 'active' THEN 1 ELSE 0 END), 0) AS available
        FROM books b LEFT JOIN loans l ON l.book_id = b.id
        GROUP BY b.id ORDER BY b.id
        """
    ).fetchall()


def list_loans():
    return get_db().execute(
        """
        SELECT l.id, l.book_id, b.title, l.borrower, l.borrowed_at, l.returned_at, l.status
        FROM loans l JOIN books b ON b.id = l.book_id
        ORDER BY l.id DESC
        """
    ).fetchall()


def create_loan(book_id, borrower):
    """Aturan bisnis: peminjaman ditolak jika stok tersedia habis."""
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")
    try:
        book = conn.execute(
            "SELECT id, title, stock_total FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if book is None:
            raise BusinessError("book_not_found", "Buku tidak ditemukan", 404)
        active = conn.execute(
            "SELECT COUNT(*) FROM loans WHERE book_id = ? AND status = 'active'",
            (book_id,),
        ).fetchone()[0]
        if active >= book["stock_total"]:
            raise BusinessError("out_of_stock", "Stok buku habis dipinjam", 409)
        cur = conn.execute(
            "INSERT INTO loans (book_id, borrower, borrowed_at, status) VALUES (?, ?, ?, 'active')",
            (book_id, borrower, now_utc()),
        )
        loan_id = cur.lastrowid
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return loan_id


def return_loan(loan_id):
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")
    try:
        loan = conn.execute("SELECT id, status FROM loans WHERE id = ?", (loan_id,)).fetchone()
        if loan is None:
            raise BusinessError("loan_not_found", "Peminjaman tidak ditemukan", 404)
        if loan["status"] == "returned":
            raise BusinessError("already_returned", "Buku sudah dikembalikan", 409)
        conn.execute(
            "UPDATE loans SET status = 'returned', returned_at = ? WHERE id = ?",
            (now_utc(), loan_id),
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def summary():
    row = get_db().execute(
        """
        SELECT
          (SELECT COUNT(*) FROM books) AS judul,
          (SELECT COALESCE(SUM(stock_total), 0) FROM books) AS stok_total,
          (SELECT COUNT(*) FROM loans WHERE status = 'active') AS pinjaman_aktif,
          (SELECT COUNT(*) FROM loans WHERE status = 'returned') AS sudah_kembali
        """
    ).fetchone()
    data = dict(row)
    data["stok_tersedia"] = data["stok_total"] - data["pinjaman_aktif"]
    return data
