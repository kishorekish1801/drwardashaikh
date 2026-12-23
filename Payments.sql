BEGIN;
CREATE TABLE IF NOT EXISTS warda_private.clinic_receipts (
 ref TEXT NOT NULL CHECK(ref ~ '^[0-9A-F]{16}$'),
 revision INTEGER NOT NULL CHECK(revision>0),
 recorded BIGINT NOT NULL,
 slot BIGINT NOT NULL,
 fee INTEGER NOT NULL CHECK(fee IN (1000,1500)),
 event TEXT NOT NULL CHECK(event IN ('paid','void','refund')),
 PRIMARY KEY(ref,revision)
);
ALTER TABLE warda_private.clinic_receipts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE warda_private.clinic_receipts FROM PUBLIC, anon, authenticated, warda_backend;
GRANT SELECT,INSERT ON TABLE warda_private.clinic_receipts TO warda_backend;
DROP POLICY IF EXISTS receipt_read ON warda_private.clinic_receipts;
DROP POLICY IF EXISTS receipt_add ON warda_private.clinic_receipts;
CREATE POLICY receipt_read ON warda_private.clinic_receipts FOR SELECT TO warda_backend USING (true);
CREATE POLICY receipt_add ON warda_private.clinic_receipts FOR INSERT TO warda_backend WITH CHECK (true);
COMMIT;
