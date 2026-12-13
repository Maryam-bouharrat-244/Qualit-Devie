BEGIN;

ALTER TABLE locations
ADD COLUMN ban_id VARCHAR(255);

CREATE INDEX locations_ban_id_idx ON locations (ban_id);

COMMIT;