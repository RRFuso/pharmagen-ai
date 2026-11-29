-- Extensões exigidas pelo modelo de dados (§9).
-- pgvector: embeddings de ligante e de proteína na camada de representação (§8.2).
CREATE EXTENSION IF NOT EXISTS vector;
-- pgcrypto: geração de UUID e hashes de proveniência (§8.3).
CREATE EXTENSION IF NOT EXISTS pgcrypto;
