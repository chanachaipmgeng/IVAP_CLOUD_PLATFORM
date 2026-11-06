# User Flow Diagrams

## 1. Authentication & Onboarding Flow

```mermaid
sequenceDiagram
    participant User
    participant Web as Web Portal
    participant API as Backend API
    participant Email as Email Service
    participant DB as Database

    %% Registration
    User->>Web: Access /register
    Web->>API: POST /auth/register
    API->>DB: Create Pending Company & Admin
    API->>Email: Send Verification Email
    API-->>Web: Success Response
    Web-->>User: Show "Check Email" Message

    %% Verification & Login
    User->>Email: Click Verification Link
    Email->>Web: Redirect to /verify-email
    Web->>API: POST /auth/verify-email
    API->>DB: Update Status to ACTIVE
    API-->>Web: Verification Success
    Web-->>User: Redirect to /login

    %% Login
    User->>Web: Enter Credentials
    Web->>API: POST /auth/login
    API->>DB: Validate User & Tenant
    DB-->>API: User Data
    API-->>Web: Return JWT Token & User Info
    Web->>Web: Store Token & Redirect to Dashboard
```

## 2. Face Enrollment Flow

```mermaid
sequenceDiagram
    participant Admin
    participant Web as Web Portal
    participant API as Backend API
    participant AI as AI Service (InsightFace)
    participant DB as Database (pgvector)

    Admin->>Web: Upload Employee Photo
    Web->>API: POST /face/enroll (Multipart)
    
    activate API
    API->>AI: Process Image (Liveness & Quality Check)
    AI-->>API: Face Embedding (512-d vector)
    
    alt Quality OK
        API->>DB: INSERT INTO face_encoding (vector, tenant_id)
        DB-->>API: Success
        API-->>Web: Enrollment Successful
        Web-->>Admin: Show Success Message
    else Quality Poor / No Face
        API-->>Web: Error: "Image quality too low"
        Web-->>Admin: Show Error & Retry
    end
    deactivate API
```

## 3. Visitor Check-in Flow (Kiosk)

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> FaceScan: User approaches Kiosk
    
    state FaceScan {
        [*] --> CaptureImage
        CaptureImage --> SendToAPI
        SendToAPI --> VerifyFace
    }

    VerifyFace --> KnownUser: Match Found (> Threshold)
    VerifyFace --> UnknownUser: No Match

    state KnownUser {
        [*] --> ShowWelcome
        ShowWelcome --> LogEntry
        LogEntry --> UnlockDoor
        UnlockDoor --> [*]
    }

    state UnknownUser {
        [*] --> ShowQRCodeOption
        ShowQRCodeOption --> ScanQR
        ScanQR --> VerifyQR
        
        state VerifyQR {
            [*] --> ValidQR
            [*] --> InvalidQR
        }
        
        ValidQR --> ShowWelcome
        InvalidQR --> ShowError
    }

    ShowError --> Idle: Timeout
    UnlockDoor --> Idle: Timeout
```
