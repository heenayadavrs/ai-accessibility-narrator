# Architecture

```mermaid
flowchart TB
  subgraph web [Web PWA]
    UI[Narration stage]
    WS[WebSocket client]
  end

  subgraph apiSvc [API]
    REST[REST routes]
    WSsrv[WS /sessions]
    Q[Job queue Redis]
  end

  subgraph worker [Inference worker]
    Pipe[Narration pipeline]
    Reg[Model registry LRU]
    Local[Local adapters]
    Cloud[Cloud adapters]
  end

  subgraph data [Data]
    PG[(Postgres pgvector)]
    Minio[(MinIO)]
  end

  UI --> REST
  UI --> WSsrv
  REST --> Q
  Q --> Pipe
  Pipe --> Reg
  Reg --> Local
  Reg --> Cloud
  Pipe --> PG
  Pipe --> Minio
  Pipe --> WSsrv
```

## Services (Compose)

| Service | Role |
| --- | --- |
| `api` | FastAPI, enqueue, sync demo path, WebSocket |
| `inference-worker` | Job consumer, model load |
| `web` | Next.js PWA |
| `postgres` | Sessions, segments, chunks (+ pgvector) |
| `redis` | Priority job queue |
| `minio` | Encrypted object storage target |

## Packages

`sessions`, `ingest`, `vision`, `ocr`, `documents`, `rag`, `speech`, `narration`, `privacy`, `inference`, `queue`, `observability`
