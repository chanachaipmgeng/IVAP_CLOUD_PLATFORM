-- แปลง face_encoding จาก partitioned (มี tenant_id) เป็นตารางธรรมดา (ไม่มี tenant_id)
-- รันใน container: cat scripts/fix-face-encoding-partition.sql | docker exec -i ivap_db psql -U ivap_user -d ivap_prod
--
-- ต้องมี extension pgvector และถ้ามีตาราง face_encoding อยู่จะ copy ข้อมูลแล้วแปลง ถ้าไม่มีจะสร้างตารางเปล่า

CREATE EXTENSION IF NOT EXISTS vector;

BEGIN;

DROP POLICY IF EXISTS tenant_isolation_policy ON face_encoding;

-- สร้างตารางใหม่ (ไม่มี tenant_id)
CREATE TABLE face_encoding_new (
    face_encoding_id uuid NOT NULL,
    member_id uuid NOT NULL,
    encoding vector(512) NOT NULL,
    created_at timestamp without time zone NOT NULL DEFAULT now(),
    PRIMARY KEY (face_encoding_id),
    CONSTRAINT face_encoding_new_member_id_fkey
        FOREIGN KEY (member_id) REFERENCES member (member_id)
);

-- copy ข้อมูลถ้าตารางเก่ามีอยู่ (ถ้าไม่มีจะ skip)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'face_encoding') THEN
    INSERT INTO face_encoding_new (face_encoding_id, member_id, encoding, created_at)
    SELECT face_encoding_id, member_id, encoding, created_at FROM face_encoding;
  END IF;
END $$;

DROP TABLE IF EXISTS face_encoding;

ALTER TABLE face_encoding_new RENAME TO face_encoding;

ALTER TABLE face_encoding ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tenant_isolation_policy ON face_encoding;

CREATE POLICY member_company_isolation_policy ON face_encoding
FOR ALL
USING (
    current_setting('app.current_member_id', true) IS NOT NULL
    AND current_setting('app.current_member_id', true) != ''
    AND (
        member_id::text = current_setting('app.current_member_id', true)
        OR
        EXISTS (
            SELECT 1
            FROM company_employee ce1
            JOIN company_employee ce2 ON ce1.company_id = ce2.company_id
            WHERE ce1.member_id = face_encoding.member_id
            AND ce2.member_id::text = current_setting('app.current_member_id', true)
            AND ce1.is_active = true
            AND ce2.is_active = true
        )
    )
)
WITH CHECK (
    current_setting('app.current_member_id', true) IS NOT NULL
    AND current_setting('app.current_member_id', true) != ''
    AND member_id::text = current_setting('app.current_member_id', true)
);

COMMIT;
