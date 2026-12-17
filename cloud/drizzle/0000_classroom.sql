CREATE TABLE classroom (id INTEGER PRIMARY KEY, rev INTEGER NOT NULL, payload BLOB NOT NULL);
--> statement-breakpoint
CREATE TABLE logins (sid TEXT PRIMARY KEY, uid INTEGER NOT NULL, gen INTEGER NOT NULL, csrf TEXT NOT NULL, expires INTEGER NOT NULL);
--> statement-breakpoint
CREATE TABLE throttle (id TEXT PRIMARY KEY, attempts INTEGER NOT NULL, expires INTEGER NOT NULL);
