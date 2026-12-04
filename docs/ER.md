# ER diagram

```mermaid
erDiagram
  NarrationSession ||--o{ NarrationSegment : has
  NarrationSession ||--o{ QATurn : has
  NarrationSession ||--o{ EventLog : has
  NarrationSession ||--o| Document : active
  Document ||--o{ DocumentPage : pages
  NarrationSession ||--o{ Chunk : scoped
  UserPreference ||--o{ NarrationSession : applies

  NarrationSession {
    string id PK
    string user_id
    string inference_mode
    json preferences
    json conversation_context
    datetime expires_at
    int last_event_id
  }

  NarrationSegment {
    string id PK
    string session_id FK
    int ordinal
    string segment_type
    string text
    json word_timestamps
    string section_id
    int page_number
  }

  Chunk {
    string id PK
    string session_id
    string parent_id
    json embedding
    string section_id
  }

  Document {
    string id PK
    string session_id FK
    int page_count
  }
```
