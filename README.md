# Peminjaman Buku - Final Project SDI (Tim 2)

Aplikasi web sederhana (Flask + SQLite) untuk membuktikan siklus rilis: build, deploy, monitor, pulihkan.

## Menjalankan lokal (Windows PowerShell)
```
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -v
$env:APP_PORT="8000"; py -3 run.py
```
Buka http://localhost:8000

## Endpoint
| Endpoint | Fungsi |
|---|---|
| `/` | Katalog + pinjam buku |
| `/loans` | Daftar peminjaman, tandai kembali |
| `/summary`, `/api/summary` | Ringkasan |
| `/health`, `/ready`, `/version` | Operasional |

Status pengerjaan: Tahap 1 selesai (aplikasi v1.0.0 + tes). Docker, CI/CD, observability: rencana.
