CREATE TABLE IF NOT EXISTS users(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, username text UNIQUE NOT NULL, password_hash text NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token text PRIMARY KEY, user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,user_id bigint NOT NULL REFERENCES users(id), question_id integer NOT NULL, answer text NOT NULL, correct boolean NOT NULL, elapsed_ms integer, created_at timestamptz DEFAULT now(), event_id uuid NOT NULL, UNIQUE(user_id,event_id));
CREATE INDEX IF NOT EXISTS attempts_user_question ON attempts(user_id,question_id,created_at);
CREATE TABLE IF NOT EXISTS legacy_imports(user_id bigint PRIMARY KEY REFERENCES users(id), payload jsonb NOT NULL);
