# IVAP Project Rules & Standards

## 1. Project Structure
- **Frontend (`IVAP_WEB`)**: Angular 16+ (Standalone Components).
- **Backend (`IVAP_SERVICE`)**: Python 3.9+ (FastAPI), Async SQLAlchemy.

## 2. Naming Conventions
### Frontend (Angular)
- **Files**: `kebab-case` (e.g., `user-list.component.ts`).
- **Classes**: `PascalCase` (e.g., `UserListComponent`).
- **Variables/Properties**: `camelCase` (e.g., `isLoggedIn`).
- **Directories**: `kebab-case` (e.g., `feature-name`).

### Backend (Python)
- **Files**: `snake_case` (e.g., `user_service.py`).
- **Classes**: `PascalCase` (e.g., `UserService`).
- **Functions/Variables**: `snake_case` (e.g., `get_user_by_id`).
- **Constants**: `UPPER_SNAKE_CASE` (e.g., `MAX_RETRY_COUNT`).

## 3. Architecture Patterns
### Backend
- **Service Layer**: Business logic resides in `services/`. Routes (`routes/`) should only handle HTTP concerns and delegate to services.
- **Database**: Use `AsyncSession` for all DB interactions.
- **Dependency Injection**: Use FastAPI's `Depends` for injecting services and DB sessions.
- **Asynchronous Tasks**: Use Celery for long-running operations (e.g., Webhooks, Video Processing).
    - **Note**: Database operations in Celery tasks must use `asyncio.run` if calling async service methods.
- **Error Handling**: Raise `HTTPException` in routers; let global exception handlers catch specific service errors if possible.

### Frontend
- **Standalone Components**: Use `standalone: true` for all new components.
- **Services**: Inject services using `providedIn: 'root'` or component-level providers.
- **State Management**: Use `RxJS` explicitly. Avoid complex state libraries unless necessary (Services as State Machines).
- **Styling**: `scss` for component-specific styles; Tailwind CSS for utility classes.

## 4. Specific Module Rules
### Webhooks
- **Persistence**: All webhooks must be persisted to `webhook_endpoints`.
- **Logs**: Every attempt must logged to `webhook_logs`.
- **Security**: Webhooks must sign payloads using HMAC-SHA256 if a secret is configured.

### Face Recognition
- **Data Privacy**: Biometric data (encodings) are stored in `pgvector` columns.
- **Enrollment**: Must require 5 angles (Front, Left, Right, Up, Down).

## 5. API & Frontend–Backend Alignment
- **Documentation**: ใช้เอกสารใน `IVAP_WEB/docs/` เป็นหลักเมื่อเชื่อม API:
  - **BACKEND_API_GAP_ANALYSIS.md** — รายการ API ที่ฝั่งหน้าจอยังไม่ได้เรียกหรือไม่ตรงกับ backend และสถานะการแก้ไข
  - **SCREEN_SERVICE_BACKEND_ALIGNMENT.md** — ความสอดคล้องหน้าจอ ↔ Service ↔ Backend (paths, mount, หน้าจอเฉพาะ)
- **Backend base**: Frontend เรียก API ผ่าน `environment.apiUrl` (เช่น `http://localhost:8000/api/v1`). Services ต้องใช้ path เฉพาะเท่านั้น (เช่น `/health/detailed`, `/visitor-extended/visits`) ไม่ซ้ำ prefix `/api/v1`
- **Standard responses**: Backend ที่ return แบบแบ่งหน้าใช้ `PaginatedResponse` (มี `data`, `total`, `page`, `size`) เพื่อให้ frontend แสดงและแบ่งหน้าถูกต้อง

## 6. Git & Version Control
- **Commits**: Use conventional commits (e.g., `feat: add webhook ui`, `fix: resolve db connection`).
- **Branches**: `feature/feature-name`, `fix/bug-name`.
