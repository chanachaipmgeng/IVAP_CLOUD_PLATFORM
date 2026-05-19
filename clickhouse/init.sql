-- ClickHouse schema for AI Vision events OLAP mirror (Phase 6 plan).
--
-- Architecture:
--   Worker → Kafka topic ai_vision.events
--     ↓ Kafka Engine (events_kafka — read from broker)
--       ↓ Materialized View (events_kafka_mv — auto INSERT)
--         ↓ events_olap (ReplacingMergeTree storage)
--
-- ทำไม ReplacingMergeTree:
--   * รองรับ at-least-once delivery จาก Kafka (duplicate id ถูกรวม)
--   * Sort key = (company_id, created_at, id) → range scan ตามบริษัทเร็ว
--   * Partition by toYYYYMM(created_at) — เหมือนแผน Postgres
--
-- ใช้กับ heatmap range > 7 วันใน Python (ดู spatial_analytics_service)

CREATE DATABASE IF NOT EXISTS ai_vision;

CREATE TABLE IF NOT EXISTS ai_vision.events_olap
(
    id UUID,
    pipeline_id UUID,
    company_id UUID,
    camera_id Nullable(UUID),
    event_type LowCardinality(String),
    confidence Nullable(Float64),
    status LowCardinality(String),
    snapshot_url Nullable(String),
    clip_url Nullable(String),
    payload String,
    timestamp DateTime64(3, 'UTC'),
    created_at DateTime64(3, 'UTC')
)
ENGINE = ReplacingMergeTree(created_at)
PARTITION BY toYYYYMM(created_at)
ORDER BY (company_id, created_at, id)
TTL toDateTime(created_at) + INTERVAL 24 MONTH;

-- ลำดับ index สำหรับ camera + event_type filter ใน analytics page
ALTER TABLE ai_vision.events_olap
    ADD INDEX IF NOT EXISTS idx_camera camera_id TYPE bloom_filter GRANULARITY 1;
ALTER TABLE ai_vision.events_olap
    ADD INDEX IF NOT EXISTS idx_event_type event_type TYPE set(0) GRANULARITY 1;

-- ── Kafka Engine sink ──
-- Kafka brokers อยู่ที่ kafka:9092 (network เดียวกันใน docker-compose)
CREATE TABLE IF NOT EXISTS ai_vision.events_kafka
(
    id UUID,
    pipeline_id UUID,
    company_id UUID,
    camera_id Nullable(UUID),
    event_type String,
    confidence Nullable(Float64),
    status Nullable(String),
    snapshot_url Nullable(String),
    clip_url Nullable(String),
    payload String,
    timestamp Nullable(String),
    created_at Nullable(String)
)
ENGINE = Kafka()
SETTINGS
    kafka_broker_list = 'kafka:9092',
    kafka_topic_list = 'ai_vision.events',
    kafka_group_name = 'clickhouse_events_olap',
    kafka_format = 'JSONEachRow',
    kafka_num_consumers = 1,
    kafka_skip_broken_messages = 100,
    input_format_skip_unknown_fields = 1,
    date_time_input_format = 'best_effort';

-- MV bridges Kafka stream → ReplacingMergeTree storage
CREATE MATERIALIZED VIEW IF NOT EXISTS ai_vision.events_kafka_mv
TO ai_vision.events_olap AS
SELECT
    coalesce(id, generateUUIDv4()) AS id,
    pipeline_id,
    company_id,
    camera_id,
    event_type,
    confidence,
    coalesce(status, 'pending') AS status,
    snapshot_url,
    clip_url,
    payload,
    coalesce(parseDateTime64BestEffortOrNull(timestamp), now64()) AS timestamp,
    coalesce(parseDateTime64BestEffortOrNull(created_at), now64()) AS created_at
FROM ai_vision.events_kafka;

-- ── Heatmap pre-aggregation (mirror migration 010) ──
-- spatial_analytics_service จะ query mat view นี้สำหรับ range > 7 วัน.
CREATE MATERIALIZED VIEW IF NOT EXISTS ai_vision.events_heatmap_daily
ENGINE = AggregatingMergeTree()
PARTITION BY toYYYYMM(day)
ORDER BY (company_id, camera_id, day, col, row_idx)
AS
SELECT
    company_id,
    camera_id,
    toDate(created_at) AS day,
    -- col / row_idx จาก bbox centroid ของ detection แรก (Phase 6 minimal viable —
    -- ส่วน detection ทั้งหมดทำใน analytics route ถ้าจำเป็น)
    toInt32(least(floor(JSONExtractFloat(payload, 'detections', 1, 'bbox', 1) * 20), 19)) AS col,
    toInt32(least(floor(JSONExtractFloat(payload, 'detections', 1, 'bbox', 2) * 20), 19)) AS row_idx,
    countState() AS cnt_state
FROM ai_vision.events_olap
WHERE JSONHas(payload, 'detections') = 1
GROUP BY company_id, camera_id, day, col, row_idx;
