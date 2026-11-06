# 📸 Face Recognition System Architecture (Updated 2026-01-23)

Summary of the current Face Recognition System architecture, following the migration to **pgvector** and **Multi-Tenant** support.

## 🚀 Key Architecture Changes (Phase 4)

The system has moved away from In-Memory FAISS indexing to a **Database-centric** approach using PostgreSQL with `pgvector`. This ensures scalability, data persistence, and native multi-tenant isolation.

### ⚡ Performance & Scalability
- **Engine:** **InsightFace (ArcFace)** with `buffalo_l` model (512-d embeddings).
- **Vector Store:** **PostgreSQL + pgvector** (`vector(512)` type).
- **Search:** **Cosine Distance** (`<=>` operator) for efficient similarity search.
- **Indexing:** **HNSW Index** (Hierarchical Navigable Small World) on `face_encoding` table for high-speed queries.
- **Partitioning:** Table partitioning by `tenant_id` to ensure data isolation and query performance for large datasets.

### 🛠️ Backend Implementation (IVAP_SERVICE)

### 1. Vector Storage (pgvector)
- **No more FAISS:** The `face_index.faiss` file and `FaceIndex` utility have been removed.
- **Direct DB Search:** Face search is performed directly via SQL query:
  ```sql
  SELECT * FROM face_encoding 
  ORDER BY encoding <=> :embedding_vector 
  LIMIT 1;
  ```
- **Benefits:**
  - **ACID Compliance:** No sync issues between DB and file-based index.
  - **Zero Downtime:** No need to "rebuild index" on startup.
  - **Scalability:** Handles millions of faces with proper indexing.

### 2. Multi-Tenancy & Security
- **Row-Level Security (RLS):** Policies enforce that a tenant can ONLY search/view their own face data.
- **Tenant Context:** `TenantMiddleware` automatically injects `tenant_id` into the DB session.
- **Partitioning:** Data is physically separated by partitions, optimizing search speed per tenant.

### 3. AI Model Management
- **On-Demand Loading:** Models (YOLO, InsightFace) are loaded only when needed.
- **LRU Cache:** `AIModelManager` uses an LRU Cache (limit 3) to manage GPU memory, automatically unloading unused models.
- **Singleton:** `ai_model_manager` instance manages the lifecycle of all AI models.

## 💻 Frontend Integration (IVAP_WEB)

### 1. Dynamic Configuration
- **Tenant Config:** App loads tenant-specific settings (Logo, Theme) on startup via `APP_INITIALIZER`.
- **Theme Service:** Applies colors dynamically to the UI.

## ⚠️ Migration Notes

### 1. Data Compatibility
- **Incompatible:** Old 128-d encodings (dlib) are incompatible.
- **Action:** Truncate `face_encoding` table and re-enroll users with the new system.

### 2. Database Setup
- **Extension:** Requires `CREATE EXTENSION vector;` in PostgreSQL.
- **Migration:** Run `alembic upgrade head` to apply the `vector001` migration.

## 📝 Rules & Conventions

### 1. Face Recognition Pipeline
- **Always** use `ai_model_manager.get_face_embedding(image)` to get the 512-d vector.
- **Always** use `FaceEncodingRepository.find_nearest_match()` for search.
- **Threshold:** Use `0.6` for Cosine Similarity (or `0.4` for Cosine Distance).

### 2. Dependency Management
- **pgvector:** Ensure `pgvector` python package is installed.
- **PostgreSQL:** Must be version 12+ with `pgvector` extension installed on the server.
