-- Apply once to a new CloudBase PG environment. Keep all data outside public.
BEGIN;
CREATE SCHEMA IF NOT EXISTS zhixu;
REVOKE ALL ON SCHEMA zhixu FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA zhixu TO service_role;
CREATE TABLE IF NOT EXISTS zhixu.classroom (
  id integer PRIMARY KEY CHECK (id = 1), rev integer NOT NULL, payload bytea NOT NULL
);
CREATE TABLE IF NOT EXISTS zhixu.logins (
  sid text PRIMARY KEY, uid integer NOT NULL, gen integer NOT NULL, csrf text NOT NULL, expires bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS zhixu.throttle (
  id text PRIMARY KEY, attempts integer NOT NULL, expires bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS zhixu.files (
  name text PRIMARY KEY, content bytea NOT NULL CHECK (octet_length(content) BETWEEN 1 AND 2097152)
);
ALTER TABLE zhixu.classroom ENABLE ROW LEVEL SECURITY;
ALTER TABLE zhixu.logins ENABLE ROW LEVEL SECURITY;
ALTER TABLE zhixu.throttle ENABLE ROW LEVEL SECURITY;
ALTER TABLE zhixu.files ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA zhixu FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA zhixu TO service_role;

-- SECURITY INVOKER preserves the caller's database role. No arbitrary SQL input.
CREATE OR REPLACE FUNCTION public.zhixu_classroom(op text, args jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog AS $fn$
DECLARE
  result jsonb;
BEGIN
  IF current_user <> 'service_role' THEN
    RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
  END IF;
  CASE op
    WHEN 'health' THEN
      SELECT to_jsonb(count(*) >= 0) INTO STRICT result FROM zhixu.classroom;
    WHEN 'read' THEN
      SELECT jsonb_build_object('rev', rev, 'payload', encode(payload, 'base64'))
        INTO result FROM zhixu.classroom WHERE id=1;
    WHEN 'seed' THEN
      INSERT INTO zhixu.classroom VALUES (1, 1, decode(args->>'data','base64')) ON CONFLICT DO NOTHING;
    WHEN 'save' THEN
      UPDATE zhixu.classroom SET payload=decode(args->>'data','base64'), rev=rev+1
        WHERE id=1 AND rev=(args->>'rev')::integer;
      RETURN to_jsonb(FOUND);
    WHEN 'ticket' THEN
      SELECT jsonb_build_object('uid', l.uid, 'gen', l.gen, 'csrf', l.csrf, 'rev', c.rev)
        INTO result FROM zhixu.logins l CROSS JOIN zhixu.classroom c
        WHERE l.sid=args->>'digest' AND l.expires>(args->>'time')::bigint AND c.id=1;
    WHEN 'logout' THEN
      DELETE FROM zhixu.logins WHERE sid=args->>'digest';
    WHEN 'login' THEN
      DELETE FROM zhixu.logins WHERE expires <= (args->>'time')::bigint OR sid=args->>'digest';
      INSERT INTO zhixu.logins(sid,uid,gen,csrf,expires)
        VALUES (args->>'sid', (args->>'uid')::integer, (args->>'gen')::integer, args->>'csrf', (args->>'expires')::bigint);
      DELETE FROM zhixu.throttle WHERE id=args->>'gate';
    WHEN 'throttle' THEN
      DELETE FROM zhixu.throttle WHERE expires <= (args->>'time')::bigint;
      INSERT INTO zhixu.throttle AS t(id,attempts,expires)
        VALUES (args->>'key', 1, (args->>'time')::bigint+600)
        ON CONFLICT(id) DO UPDATE SET attempts=t.attempts+1
        RETURNING jsonb_build_object('attempts',t.attempts) INTO result;
    WHEN 'clear' THEN
      DELETE FROM zhixu.throttle WHERE id=args->>'key';
    WHEN 'put' THEN
      INSERT INTO zhixu.files VALUES(args->>'name', decode(args->>'data','base64'));
    WHEN 'heads' THEN
      RETURN to_jsonb(NOT EXISTS (
        SELECT 1 FROM jsonb_array_elements_text(args->'names') AS pages(filename)
        WHERE NOT EXISTS (SELECT 1 FROM zhixu.files WHERE name=pages.filename)
      ));
    WHEN 'head' THEN
      RETURN to_jsonb(EXISTS(SELECT 1 FROM zhixu.files WHERE name=args->>'name'));
    WHEN 'get' THEN
      SELECT jsonb_build_object('data',encode(content,'base64')) INTO result FROM zhixu.files WHERE name=args->>'name';
    ELSE
      RAISE EXCEPTION 'unknown operation' USING ERRCODE='22023';
  END CASE;
  RETURN coalesce(result, 'null'::jsonb);
END
$fn$;
REVOKE ALL ON FUNCTION public.zhixu_classroom(text,jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.zhixu_classroom(text,jsonb) TO service_role;
COMMIT;
