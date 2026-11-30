ALTER TABLE seminars ADD COLUMN registration_open boolean NOT NULL DEFAULT true;

INSERT INTO seminars (title, capacity) VALUES ('업무 자동화 실습', 8);
