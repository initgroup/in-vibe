CREATE TABLE seminars (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 120),
    capacity integer NOT NULL CHECK (capacity BETWEEN 1 AND 10000)
);

CREATE TABLE bookings (
    session_id bigint NOT NULL REFERENCES seminars(id),
    attendee_key uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (session_id, attendee_key)
);

INSERT INTO seminars (title, capacity) VALUES ('바이브코딩 실습 세미나', 1);
