"""Run an isolated loopback-only PostgreSQL cluster and the Flask demo."""
import argparse
import os
import secrets
import shutil
import socket
import subprocess
import sys
import webbrowser
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.parse import quote

import psycopg2
from werkzeug.serving import make_server

from app import app
from init_db import initialize

HOME = Path(__file__).resolve().parent / ".local"
HOST = "127.0.0.1"


def postgres_bin():
    candidates = []
    if shutil.which("pg_ctl"):
        candidates.append(Path(shutil.which("pg_ctl")).parent)
    base = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
    if base.is_dir():
        versions = sorted((p for p in base.iterdir() if p.name.isdigit()),
                          key=lambda path: int(path.name), reverse=True)
        candidates.extend(p / "bin" for p in versions)
    for path in candidates:
        if (path / "initdb.exe").exists() or (path / "initdb").exists():
            return path
    raise RuntimeError("找不到 PostgreSQL，請安裝 PostgreSQL 或將它的 bin 資料夾加入 PATH。")


def free_port(preferred):
    with socket.socket() as sock:
        try:
            sock.bind((HOST, preferred))
        except OSError:
            sock.bind((HOST, 0))
        return sock.getsockname()[1]


@contextmanager
def local_database(folder=HOME):
    """Own only this demo's cluster. Never use an existing PostgreSQL service."""
    folder = Path(folder).resolve()
    folder.mkdir(exist_ok=True, parents=True)
    pg = postgres_bin()
    data, password_file = folder / "pgdata", folder / "postgres.pass"
    ctl = [str(pg / "pg_ctl"), "-D", str(data)]
    if not (data / "PG_VERSION").is_file():
        password_file.write_text(secrets.token_hex(24) + "\n", encoding="ascii")
        subprocess.run([str(pg / "initdb"), "-D", str(data), "-U", "villa",
                        "--auth=scram-sha-256", "--encoding=UTF8", "--locale=C",
                        "--pwfile", str(password_file), "--no-instructions"], check=True)
    if not password_file.is_file():
        raise RuntimeError("找不到本機資料庫密碼檔。請確認 .local 是完整的原資料夾。")
    password = password_file.read_text(encoding="ascii").strip()
    already_running = subprocess.run(ctl + ["status"], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL).returncode == 0
    if already_running:
        port = int((data / "postmaster.pid").read_text(encoding="utf-8").splitlines()[3])
    else:
        port = free_port(55432)
        subprocess.run(ctl + ["-o", f"-p {port} -h {HOST}", "-l", str(folder / "postgres.log"),
                              "-w", "-t", "60", "start"], check=True)
    try:
        base = f"postgresql://villa:{quote(password, safe='')}@{HOST}:{port}/"
        with closing(psycopg2.connect(base + "postgres", connect_timeout=5)) as connection:
            connection.autocommit = True
            with connection.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = 'hotel'")
                if not cur.fetchone():
                    cur.execute("CREATE DATABASE hotel")
        yield base + "hotel", port
    finally:
        if not already_running:
            subprocess.run(ctl + ["-m", "fast", "-w", "stop"], check=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--check", action="store_true", help="Run a health check then stop.")
    args = parser.parse_args()
    with local_database() as (url, db_port):
        app.config.update(DATABASE_URL=url, SECRET_KEY=secrets.token_hex(32),
                          LOCAL_DEMO=True, SESSION_COOKIE_SECURE=False)
        with app.app_context():
            initialize(sample=True)
        if args.check:
            with app.test_client() as client:
                if client.get("/health").status_code != 200 or client.get("/").status_code != 200:
                    raise RuntimeError("網站測試失敗。")
            print("Aura Villa OK")
            return
        port = free_port(5000)
        address = f"http://{HOST}:{port}/"
        with make_server(HOST, port, app, threaded=True) as server:
            print(f"\n山嵐旅宿   {address}\nPostgreSQL   {HOST}:{db_port}   hotel / villa")
            print("請保持這個視窗開啟，結束時按 Ctrl+C。\n", flush=True)
            if not args.no_browser:
                webbrowser.open(address)
            server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError, subprocess.CalledProcessError, psycopg2.Error) as exc:
        print(f"無法啟動：{exc}", file=sys.stderr)
        sys.exit(1)
