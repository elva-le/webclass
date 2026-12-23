"""Integration tests use a new private PostgreSQL cluster, never DATABASE_URL."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import timedelta
from threading import Barrier

from app import app, database, today
from init_db import initialize
from local_demo import HOME, local_database


class BookingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        HOME.mkdir(exist_ok=True)
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        tmp = stack.enter_context(tempfile.TemporaryDirectory(dir=HOME))
        url, _ = stack.enter_context(local_database(tmp))
        old_config = app.config.copy()
        stack.callback(app.config.update, old_config)
        app.config.update(TESTING=True, DATABASE_URL=url, SECRET_KEY="tests-only",
                          LOCAL_DEMO=True, SESSION_COOKIE_SECURE=False)
        initialize(sample=True)

    def setUp(self):
        self.client = app.test_client()
        self.start = today() + timedelta(days=60)

    def post(self, room="J1", duration=2, offset=0, client=None, **changes):
        client = client or self.client
        client.get("/")
        with client.session_transaction() as state:
            token = state["csrf"]
        arrival = self.start + timedelta(days=offset)
        data = dict(csrf=token, room=room, name="測試房客", phone="0000-000-000",
                    check_in=arrival.isoformat(),
                    check_out=(arrival + timedelta(days=duration)).isoformat())
        data.update(changes)
        return client.post("/book", data=data)

    def test_initialization_is_repeatable(self):
        with database() as cur:
            cur.execute('SELECT count(*) FROM "Room"')
            self.assertEqual(cur.fetchone()[0], 12)
            cur.execute('SELECT count(*) FROM "BookOrder"')
            before = cur.fetchone()[0]
        initialize(sample=True)
        with database() as cur:
            cur.execute('SELECT count(*) FROM "BookOrder"')
            self.assertEqual(cur.fetchone()[0], before)
        self.assertEqual(self.client.get("/health").json, {"status": "ok"})

    def test_insert_and_refresh(self):
        res = self.post(room="T1", duration=3, name="春風旅人", phone="0000-123-000")
        self.assertEqual(res.status_code, 303)
        page = self.client.get(res.location).get_data(as_text=True)
        self.assertIn("訂房成功", page)
        self.assertIn("春風旅人", page)
        self.assertNotIn("0000-123-000", page)
        self.assertNotIn("訂房成功", self.client.get("/").get_data(as_text=True))
        with database() as cur:
            cur.execute('''SELECT booker_phone, booked_rooms, count(*)
                           FROM "BookOrder" JOIN "BookRoom" USING (book_id)
                           WHERE booker_name = %s GROUP BY booker_phone, booked_rooms''',
                        ("春風旅人",))
            self.assertEqual(cur.fetchall(), [("0000-123-000", ["T1"], 3)])

    def test_overlap_and_adjacent_stay(self):
        self.assertEqual(self.post("T2").status_code, 303)
        self.assertEqual(self.post("T2", offset=1).status_code, 400)
        self.assertEqual(self.post("T2", offset=2).status_code, 303)
        response = self.client.get("/availability", query_string={
            "check_in": self.start.isoformat(),
            "check_out": (self.start + timedelta(days=1)).isoformat()})
        self.assertIn("T2", response.json["busy"])

    def test_validation_and_csrf(self):
        for fields in (dict(check_in="bad-date"), dict(duration=0), dict(duration=-1),
                       dict(duration=31), dict(offset=-90), dict(phone="abc"),
                       dict(name="  "), dict(room="Z9"), dict(csrf="wrong")):
            with self.subTest(fields=fields):
                self.assertEqual(self.post(**fields).status_code, 400)
        self.assertEqual(self.client.get("/book").status_code, 405)

    def test_concurrent_submissions(self):
        ready = Barrier(2)

        def attempt(_):
            client = app.test_client()
            ready.wait(timeout=10)
            return self.post("B3", client=client).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(attempt, range(2)))
        self.assertEqual(statuses, [303, 400])

    def test_original_multi_room_order(self):
        with database() as cur:
            cur.execute('''INSERT INTO "BookOrder"
                           (check_in_date, check_out_date, booker_name, booker_phone, booked_rooms)
                           VALUES (%s, %s, %s, %s, %s)''',
                        (self.start, self.start + timedelta(days=1),
                         "範例訂單", "0000000000", ["A1", "A2"]))
        for room in ("A1", "A2"):
            self.assertEqual(self.post(room).status_code, 400)

    def test_public_list_escapes_and_masks(self):
        self.assertEqual(self.post("C1", name="<b>測試</b>").status_code, 303)
        self.assertIn("&lt;b&gt;測試", self.client.get("/").get_data(as_text=True))
        app.config["LOCAL_DEMO"] = False
        try:
            page = self.client.get("/").get_data(as_text=True)
            self.assertNotIn("測試</b>", page)
            self.assertIn("&lt;＊＊", page)
        finally:
            app.config["LOCAL_DEMO"] = True

    def test_status_filters(self):
        for status in ("staying", "past", "upcoming"):
            page = self.client.get("/?status=" + status).get_data(as_text=True)
            self.assertIn('class="badge ' + status + '"', page)
            for other in {"staying", "past", "upcoming"} - {status}:
                self.assertNotIn('class="badge ' + other + '"', page)


if __name__ == "__main__":
    unittest.main()
