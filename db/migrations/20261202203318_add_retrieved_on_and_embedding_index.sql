-- migrate:up

-- The day each listing was last read from its source page, shown next to the
-- deadline so users know when to double-check it. The listings already loaded
-- were all collected on 2026-11-23.
ALTER TABLE grants ADD COLUMN retrieved_on date;
UPDATE grants SET retrieved_on = '2026-11-23';
ALTER TABLE grants ALTER COLUMN retrieved_on SET NOT NULL;

-- Finds the grants nearest in meaning to a profile without scanning every row.
CREATE INDEX grants_embedding_idx ON grants USING hnsw (embedding vector_cosine_ops);

-- migrate:down
