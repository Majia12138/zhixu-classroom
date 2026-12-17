// Persistent operations shared by the D1 and PostgreSQL classroom adapters.
export function d1(db) {
  function sql(query, ...args) {
    const statement = db.prepare(query)
    return args.length ? statement.bind(...args) : statement
  }
  return {
    health: async () => (await sql("SELECT COUNT(*) AS n FROM classroom").first()).n >= 0,
    read: () => sql("SELECT rev,payload FROM classroom WHERE id=1").first(),
    seed: (data) => sql("INSERT OR IGNORE INTO classroom(id,rev,payload) VALUES(1,1,?)", data).run(),
    async save(data, rev) {
      const out = await sql("UPDATE classroom SET payload=?,rev=rev+1 WHERE id=1 AND rev=?", data, rev).run()
      return out.meta.changes === 1
    },
    async throttle(key, time) {
      await sql("DELETE FROM throttle WHERE expires <= ?", time).run()
      return sql(
        "INSERT INTO throttle (id,attempts,expires) VALUES(?,1,?) ON CONFLICT(id) DO UPDATE SET attempts=attempts+1 RETURNING attempts",
        key, time + 600,
      ).first()
    },
    clear: (key) => sql("DELETE FROM throttle WHERE id=?", key).run(),
    async ticket(digest, time, withRev) {
      const row = await sql("SELECT * FROM logins WHERE sid=? AND expires>?", digest, time).first()
      if (row && withRev) row.rev = (await sql("SELECT rev FROM classroom WHERE id=1").first())?.rev
      return row
    },
    logout: (digest) => sql("DELETE FROM logins WHERE sid=?", digest).run(),
    async login({ time, digest, sid, uid, gen, csrf, expires, gate }) {
      await sql("DELETE FROM logins WHERE expires <= ? OR sid=?", time, digest).run()
      await sql("INSERT INTO logins(sid,uid,gen,csrf,expires) VALUES(?,?,?,?,?)", sid, uid, gen, csrf, expires).run()
      await sql("DELETE FROM throttle WHERE id=?", gate).run()
    },
  }
}
