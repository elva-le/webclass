"""Aura Villa | Flask + PostgreSQL hotel booking exercise."""
import os
import re
import secrets
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta, timezone

import psycopg2
from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for

load_dotenv()
app = Flask(__name__)
app.config.update(
    DATABASE_URL=os.getenv("DATABASE_URL"),
    SECRET_KEY=os.getenv("SECRET_KEY"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("RENDER")),
    MAX_CONTENT_LENGTH=16 * 1024,
    LOCAL_DEMO=False,
)
TAIWAN = timezone(timedelta(hours=8))
WEEK = "一二三四五六日"
DAY = timedelta(days=1)
FILTERS = {"all": "全部", "upcoming": "待入住", "staying": "入住中", "past": "已退房"}
PAGE_SIZE = 8


def today():
    return datetime.now(TAIWAN).date()


@contextmanager
def database():
    """Each transaction commits on success, otherwise rolls back and closes."""
    if not app.config["DATABASE_URL"]:
        raise psycopg2.OperationalError("Missing DATABASE_URL")
    with closing(psycopg2.connect(app.config["DATABASE_URL"], connect_timeout=6)) as conn:
        with conn, conn.cursor() as cur:
            cur.execute("SET LOCAL TIME ZONE 'Asia/Taipei'")
            cur.execute("SET LOCAL statement_timeout = '8s'")
            yield cur


def parse_dates(form):
    try:
        arrival = date.fromisoformat(form.get("check_in", ""))
        departure = date.fromisoformat(form.get("check_out", ""))
    except ValueError:
        raise ValueError("請填寫有效的入住與退房日期。") from None
    if arrival < today():
        raise ValueError("入住日期不能早於今天。")
    if departure <= arrival:
        raise ValueError("退房日期必須晚於入住日期。")
    if (departure - arrival).days > 30:
        raise ValueError("每筆訂單最多可預訂 30 晚。")
    return arrival, departure


def occupied_rooms(cur, arrival, departure):
    # A check-out day can be booked again. The course dump can contain
    # multi-room orders or orders without a matching BookRoom row.
    cur.execute("""
        SELECT unnest(booked_rooms) FROM public."BookOrder"
        WHERE check_in_date < %s AND check_out_date > %s
        UNION
        SELECT room_id FROM public."BookRoom" WHERE room_date >= %s AND room_date < %s
    """, (departure, arrival, arrival, departure))
    return {row[0] for row in cur.fetchall()}


def insert_order(cur, arrival, departure, name, phone, room):
    # Lock this specific room before checking again. Two concurrent
    # requests must not reserve the same room for an overlapping night.
    cur.execute('SELECT room_id FROM public."Room" WHERE room_id = %s FOR UPDATE', (room,))
    if not cur.fetchone():
        raise ValueError("請從清單選擇一間客房。")
    if room in occupied_rooms(cur, arrival, departure):
        raise ValueError("這間客房在所選日期已被預訂，請改選其他客房或日期。")
    cur.execute("""
        INSERT INTO public."BookOrder"
            (check_in_date, check_out_date, booker_name, booker_phone, booked_rooms)
        VALUES (%s, %s, %s, %s, %s) RETURNING book_id
    """, (arrival, departure, name, phone, [room]))
    order_id = cur.fetchone()[0]
    cur.execute("""
        INSERT INTO public."BookRoom" (book_id, room_id, room_date)
        SELECT %s, %s, %s::date + n FROM generate_series(0, %s) AS n
    """, (order_id, room, arrival, (departure - arrival).days - 1))
    return order_id


def list_orders(cur, status, current, page):
    # Neither phone nor email is selected for the listing.
    conditions = {
        "all": ("TRUE", ()),
        "upcoming": ("check_in_date > %s", (current,)),
        "staying": ("check_in_date <= %s AND check_out_date > %s", (current, current)),
        "past": ("check_out_date <= %s", (current,)),
    }
    where, params = conditions[status]  # Only fixed SQL fragments from the dictionary.
    query = ' FROM public."BookOrder" WHERE ' + where
    cur.execute("SELECT count(*)" + query, params)
    count = cur.fetchone()[0]
    pages = max(1, (count + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(1, min(page, pages))
    cur.execute("SELECT book_id, booker_name, booked_rooms, check_in_date, check_out_date"
                + query + " ORDER BY book_id DESC LIMIT %s OFFSET %s",
                params + (PAGE_SIZE, (page - 1) * PAGE_SIZE))
    orders = []
    for number, name, rooms, arrival, departure in cur.fetchall():
        state = "upcoming" if arrival > current else "past" if departure <= current else "staying"
        # The isolated Windows demo only contains fictional guests.
        display_name = name if app.config["LOCAL_DEMO"] else (name[:1] + "＊＊" if len(name) > 1 else "＊＊")
        orders.append(dict(number=number, name=display_name, rooms=rooms, arrival=arrival,
                           departure=departure, nights=(departure - arrival).days, state=state))
    return orders, count, page, pages


def dashboard(values=None, error=None, code=200):
    if not app.secret_key:
        return render_template("error.html"), 503
    current = today()
    values = values or dict(check_in=current.isoformat(), check_out=(current + DAY).isoformat())
    selected = request.args.get("status", "all")
    if selected not in FILTERS:
        selected = "all"
    page = request.args.get("page", 1, type=int)
    try:
        interval = parse_dates(values)
    except ValueError:
        interval = None
    with database() as cur:
        cur.execute('SELECT room_id, room_name FROM public."Room" ORDER BY zone_id, room_id')
        rooms = dict(cur.fetchall())
        busy = occupied_rooms(cur, *interval) if interval else set()
        orders, count, page, pages = list_orders(cur, selected, current, page)
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(32)
    return render_template("index.html", orders=orders, rooms=rooms, busy=busy, values=values,
                           filters=FILTERS, selected=selected, count=count, today=current,
                           week=WEEK, error=error, page=page, pages=pages,
                           demo=app.config["LOCAL_DEMO"]), code


@app.get("/")
def index():
    return dashboard()


@app.get("/availability")
def availability():
    try:
        interval = parse_dates(request.args)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    with database() as cur:
        return jsonify(busy=sorted(occupied_rooms(cur, *interval)))


@app.post("/book")
def book():
    token = request.form.get("csrf", "")
    if not session.get("csrf") or not token.isascii() or not secrets.compare_digest(token, session["csrf"]):
        return dashboard(error="表單已過期，請重新填寫。", code=400)
    values = {key: request.form.get(key, "").strip()
              for key in ("check_in", "check_out", "name", "phone", "room")}
    try:
        arrival, departure = parse_dates(values)
        name, phone, room = values["name"], values["phone"], values["room"]
        if not 1 <= len(name) <= 40 or not name.isprintable():
            raise ValueError("請填寫訂房人姓名，最多 40 個字。")
        if (not re.fullmatch(r"\+?[0-9() -]{7,23}", phone)
                or not 7 <= len(re.sub(r"\D", "", phone)) <= 15):
            raise ValueError("聯絡電話請輸入 7 至 15 位數字，可含空格、括號或連字號。")
        if not room or not room.isalnum() or len(room) > 10:
            raise ValueError("請選擇可預訂的客房。")
        with database() as cur:
            number = insert_order(cur, arrival, departure, name, phone, room)
    except ValueError as exc:
        return dashboard(values, str(exc), 400)
    except psycopg2.errors.UniqueViolation:
        return dashboard(values, "此客房剛被預訂，請重新選擇。", 409)
    flash(f"訂房成功！訂單 #{number:04d}，客房 {room}，共 {(departure - arrival).days} 晚。")
    return redirect(url_for("index", _anchor="bookings"), code=303)


@app.get("/health")
def health():
    with database() as cur:
        for table in ('"BookOrder"', '"Room"', '"BookRoom"'):
            cur.execute("SELECT 1 FROM public." + table + " LIMIT 1")
    return jsonify(status="ok")


@app.errorhandler(psycopg2.Error)
def database_error(error):
    # Do not print connection strings, SQL parameters or guest data in logs.
    app.logger.error("PostgreSQL error: %s (%s)", type(error).__name__, error.pgcode)
    if request.path in ("/availability", "/health"):
        return jsonify(error="資料庫暫時無法使用。"), 503
    return render_template("error.html"), 503


@app.after_request
def headers(response):
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
