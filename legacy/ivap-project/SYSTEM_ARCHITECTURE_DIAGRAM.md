# System Architecture Diagram

```mermaid
graph TB
    subgraph Client Layer
        Web[Angular Web App]
        Kiosk[Kiosk App]
        Mobile[Mobile App]
    end

    subgraph API Gateway / Load Balancer
        Nginx[Nginx / Traefik]
    end

    subgraph Application Layer
        API[FastAPI Backend Service]
        Worker[Celery Worker]
        Beat[Celery Beat Scheduler]
    end

    subgraph AI & Processing Layer
        InsightFace[InsightFace Engine]
        YOLO[YOLOv8 Engine]
        DeepSORT[DeepSORT Tracker]
    end

    subgraph Data Layer
        Postgres[(PostgreSQL DB)]
        Redis[(Redis Cache & Broker)]
        S3[Object Storage (MinIO/S3)]
    end

    %% Connections
    Web -->|HTTPS/WSS| Nginx
    Kiosk -->|HTTPS| Nginx
    Mobile -->|HTTPS| Nginx

    Nginx -->|Proxy| API

    API -->|Read/Write| Postgres
    API -->|Cache/PubSub| Redis
    API -->|Store Images| S3
    API -->|Async Tasks| Redis

    Redis -->|Task Queue| Worker
    Beat -->|Schedule| Redis

    Worker -->|Process Video| YOLO
    Worker -->|Recognize Face| InsightFace
    Worker -->|Track Objects| DeepSORT
    Worker -->|Update DB| Postgres
    Worker -->|Save Results| S3

    %% Detailed Interactions
    API -.->|Real-time Events| Web
    API -.->|Webhooks| Client_System[External Client System]

    classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px;
    classDef service fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px;
    classDef data fill:#fff3e0,stroke:#ef6c00,stroke-width:2px;
    classDef ai fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px;

    class Web,Kiosk,Mobile client;
    class API,Worker,Beat,Nginx service;
    class Postgres,Redis,S3 data;
    class InsightFace,YOLO,DeepSORT ai;
```
