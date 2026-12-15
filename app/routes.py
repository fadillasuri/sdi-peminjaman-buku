
from datetime import datetime, timezone

from flask import (
    Blueprint,
    current_app,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
    flash,
    get_flashed_messages,
)

from . import db

bp = Blueprint("main", __name__)


def wants_json():
    return request.is_json or request.accept_mimetypes.best == "application/json"


def payload():
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()


def error_response(code, message, status, template=None, **ctx):
    if wants_json() or template is None:
        return jsonify(
            error=code,
            message=message,
            request_id=g.request_id
        ), status

    return render_template(
        template,
        error=message,
        **ctx
    ), status


# ---------- Layar 1: Katalog + form pinjam ----------
@bp.get("/")
def catalog():
    return render_template(
        "books.html",
        books=db.list_books(),
        error=None
    )


# ---------- Layar 2: Daftar peminjaman ----------
@bp.get("/loans")
def loans():
    rows = db.list_loans()

    if wants_json():
        return jsonify(
            loans=[dict(r) for r in rows],
            request_id=g.request_id
        )

    notices = get_flashed_messages(with_categories=True)

    notice = next(
        (
            message
            for category, message in notices
            if category == "success"
        ),
        None
    )

    return render_template(
        "loans.html",
        loans=rows,
        error=None,
        notice=notice
    )


# ---------- Proses peminjaman ----------
@bp.post("/loans")
def borrow():
    data = payload()

    borrower = str(data.get("borrower", "")).strip()

    try:
        book_id = int(data.get("book_id"))
    except (TypeError, ValueError):
        return error_response(
            "book_id_invalid",
            "book_id harus berupa angka",
            400,
            "books.html",
            books=db.list_books()
        )

    if not 1 <= len(borrower) <= 60:
        return error_response(
            "borrower_invalid",
            "Nama peminjam wajib diisi (1-60 karakter)",
            400,
            "books.html",
            books=db.list_books()
        )

    try:
        loan_id = db.create_loan(book_id, borrower)

    except db.BusinessError as e:
        return error_response(
            e.code,
            e.message,
            e.status,
            "books.html",
            books=db.list_books()
        )

    if wants_json():
        return jsonify(
            id=loan_id,
            status="active",
            request_id=g.request_id
        ), 201

    flash("Buku berhasil dipinjam.", "success")

    return redirect(
        url_for("main.loans"),
        code=303
    )


# ---------- Proses pengembalian ----------
@bp.post("/loans/<int:loan_id>/return")
def give_back(loan_id):
    try:
        db.return_loan(loan_id)

    except db.BusinessError as e:
        return error_response(
            e.code,
            e.message,
            e.status,
            "loans.html",
            loans=db.list_loans()
        )

    if wants_json():
        return jsonify(
            id=loan_id,
            status="returned",
            request_id=g.request_id
        )

    flash("Buku berhasil dikembalikan.", "success")

    return redirect(
        url_for("main.loans"),
        code=303
    )


# ---------- Layar 3: Ringkasan ----------
@bp.get("/summary")
def summary_page():
    return render_template(
        "summary.html",
        s=db.summary()
    )


@bp.get("/api/summary")
def summary_api():
    return jsonify(
        **db.summary(),
        request_id=g.request_id
    )


# ---------- Endpoint operasional ----------
@bp.get("/health")
def health():
    return jsonify(
        status="ok",
        request_id=g.request_id
    )


@bp.get("/ready")
def ready():
    try:
        db.get_db().execute(
            "SELECT COUNT(*) FROM books"
        ).fetchone()

    except Exception as exc:
        return jsonify(
            status="not_ready",
            detail=str(exc),
            request_id=g.request_id
        ), 503

    return jsonify(
        status="ready",
        request_id=g.request_id
    )


@bp.get("/version")
def version():
    cfg = current_app.config

    return jsonify(
        version=cfg["APP_VERSION"],
        commit=cfg["GIT_COMMIT"],
        environment=cfg["APP_ENV"],
        started_at=cfg["STARTED_AT"],
        request_id=g.request_id,
    )
