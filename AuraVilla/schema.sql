-- Minimal subset of the course hotel schema. Run only on a lab database.
-- No DROP, TRUNCATE, credentials or real guest records.
CREATE TABLE IF NOT EXISTS public."Room" (
    room_id varchar PRIMARY KEY,
    zone_id integer NOT NULL,
    room_name varchar(10) NOT NULL
);

CREATE TABLE IF NOT EXISTS public."BookOrder" (
    book_date timestamp DEFAULT now() NOT NULL,
    book_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    check_in_date date NOT NULL,
    check_out_date date NOT NULL,
    booker_name varchar NOT NULL,
    booker_phone varchar NOT NULL,
    booker_email varchar,
    details json,
    booked_rooms varchar[] NOT NULL,
    CHECK (check_out_date > check_in_date)
);

CREATE TABLE IF NOT EXISTS public."BookRoom" (
    book_id bigint REFERENCES public."BookOrder"(book_id),
    room_id varchar REFERENCES public."Room"(room_id),
    room_date date NOT NULL,
    PRIMARY KEY (book_id, room_id, room_date),
    UNIQUE (room_id, room_date)
);

INSERT INTO public."Room" (room_id, zone_id, room_name) VALUES
    ('J1', 1, '獅子'),     ('J2', 1, '北極熊'),
    ('T1', 1, '斑馬'),     ('T2', 1, '麋鹿'),
    ('T3', 1, '犀牛'),     ('T5', 1, '長頸鹿'),
    ('A1', 2, '象徵主義'), ('A2', 2, '未來主義'),
    ('B1', 2, '浪漫主義'), ('B2', 2, '超現實主義'),
    ('B3', 2, '意識流主義'), ('C1', 2, '表現主義')
ON CONFLICT (room_id) DO NOTHING;
