BEGIN;
ALTER TABLE warda_private.clinic_receipts ADD COLUMN IF NOT EXISTS payer TEXT;
CREATE TABLE IF NOT EXISTS warda_private.book_orders (
 ref TEXT PRIMARY KEY, owner_hash TEXT NOT NULL, buyer TEXT NOT NULL CHECK(length(buyer) BETWEEN 2 AND 70),
 book TEXT NOT NULL CHECK(book IN ('ceo','careers','hygiene','diseases')),
 fee INTEGER NOT NULL CHECK(fee=500), created BIGINT NOT NULL, paid BIGINT,
 provider TEXT NOT NULL CHECK(provider='nayapay'),
 proof TEXT UNIQUE,
 CHECK(paid IS NULL OR proof IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS book_owner ON warda_private.book_orders(owner_hash,book,created);
ALTER TABLE warda_private.book_orders ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON warda_private.book_orders FROM PUBLIC,anon,authenticated,warda_backend;
GRANT SELECT, INSERT ON warda_private.book_orders TO warda_backend;
GRANT UPDATE(paid,proof) ON warda_private.book_orders TO warda_backend;
DROP POLICY IF EXISTS book_server ON warda_private.book_orders;
CREATE POLICY book_server ON warda_private.book_orders FOR ALL TO warda_backend USING(true) WITH CHECK(true);
COMMIT;
