# Database Schema Diagram

```mermaid
erDiagram
    %% Core Organization
    Company ||--o{ Department : has
    Company ||--o{ Position : has
    Company ||--o{ CompanyEmployee : employs
    Company ||--o{ Visitor : manages
    Company ||--o{ Event : hosts
    Company ||--o{ Device : owns
    
    Department ||--o{ CompanyEmployee : contains
    Position ||--o{ CompanyEmployee : contains
    
    %% User & Auth
    Member ||--o{ CompanyEmployee : associated_with
    Member ||--o{ FaceEncoding : has
    Member ||--o{ BiometricData : has
    
    %% Access Control
    Device ||--o{ Door : controls
    Door ||--o{ AccessLog : logs
    CompanyEmployee ||--o{ AccessLog : generates
    Visitor ||--o{ AccessLog : generates
    
    %% Face Recognition (pgvector)
    FaceEncoding {
        uuid face_encoding_id PK
        uuid tenant_id FK "Partition Key"
        uuid member_id FK
        vector encoding "512-d"
        timestamp created_at
    }
    
    %% Metering & Billing
    Company ||--o{ UsageAggregate : billed_for
    UsageAggregate {
        uuid aggregate_id PK
        uuid tenant_id FK
        date usage_date
        enum event_type "API_CALL, FACE_MATCH, GPU_MINUTES"
        int total_quantity
    }
    
    MeteringEvent {
        uuid event_id PK
        uuid tenant_id FK
        enum event_type
        int quantity
        timestamp timestamp
    }

    %% Relationships
    CompanyEmployee {
        uuid company_employee_id PK
        uuid member_id FK
        uuid company_id FK
        string employee_id
    }
    
    Member {
        uuid member_id PK
        string username
        string email
        string password_hash
    }
    
    Visitor {
        uuid visitor_id PK
        uuid company_id FK
        string first_name
        string last_name
        string status
    }
```
