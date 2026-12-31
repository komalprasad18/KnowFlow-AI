# KnowFlow AI

### Secure, Version-Aware Enterprise Knowledge Assistant

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20Database-DC244C)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Gemini](https://img.shields.io/badge/Google-Gemini-4285F4?logo=google&logoColor=white)
![RAG](https://img.shields.io/badge/Architecture-RAG-8B5CF6)

KnowFlow AI is an enterprise knowledge assistant built using Retrieval-Augmented Generation (RAG). It helps employees find accurate, permission-aware and evidence-backed answers from company policy documents.

The system combines hybrid retrieval, cross-encoder reranking, temporal policy filtering, role-based access control and evidence validation to address common challenges in enterprise document retrieval.

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Knowledge Base](#knowledge-base)
- [RAG Pipeline](#rag-pipeline)
- [Security Architecture](#security-architecture)
- [Example Queries](#example-queries)
- [Evaluation Results](#evaluation-results)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Running the Application](#running-the-application)
- [Testing and Evaluation](#testing-and-evaluation)
- [Limitations](#limitations)
- [Future Improvements](#future-improvements)
- [Author](#author)

---

## Problem Statement

Organizations maintain large collections of internal documents covering employee benefits, financial procedures, security requirements and operational policies.

Retrieving information from these documents presents several challenges.

- Multiple versions of the same policy may contain conflicting information.
- Employees may receive outdated answers.
- Traditional semantic search can miss exact terminology and numerical conditions.
- Language models can generate unsupported information.
- Employees may attempt to access restricted documents.
- Generated answers may lack verifiable references.

KnowFlow AI addresses these challenges through a retrieval architecture that considers document relevance, effective dates, user permissions and supporting evidence.

---

## Key Features

### Hybrid Retrieval

- Dense semantic retrieval using BGE embeddings.
- Sparse keyword retrieval using BM25.
- Reciprocal Rank Fusion (RRF).
- Cross-encoder reranking.
- Multi-section evidence selection.

### Version-Aware Retrieval

- Current and historical policy retrieval.
- Effective-date filtering.
- Explicit policy version queries.
- Historical policy comparisons.
- Detection of overlapping policy versions.
- Temporal evidence coverage validation.

### Evidence-Grounded Generation

- Gemini-powered answer generation.
- Structured response generation.
- Application-controlled citations.
- Numerical and temporal validation.
- Original policy passage verification.
- Insufficient-evidence handling.
- Authorized policy excerpts during selected generation failures.

### Enterprise Security

- Role-Based Access Control (RBAC).
- API key authentication.
- Prompt injection pattern detection.
- Credential extraction protection.
- Permission verification before retrieval and generation.
- Read-only assistant behaviour.
- Permission-aware evidence selection.

### Interactive Frontend

- React-based conversational interface.
- Conversation navigation.
- Suggested policy questions.
- Expandable document citations.
- Historical and current policy labels.
- Document library.
- Policy version viewer.
- Evaluation dashboard.
- Backend connectivity indicator.
- Responsive dark-themed interface.

---

## System Architecture

```mermaid
flowchart TD
    A[Employee] --> B[React Frontend]
    B --> C[FastAPI Backend]

    C --> D[Authentication and RBAC]
    D --> E[Input Security and Query Router]

    E -->|Direct response| F[Greeting or Refusal]
    E -->|Policy question| G[Query Analyzer]

    G --> H[Temporal Filtering]
    H --> I[Authorized Document Selection]

    I --> J[Dense Retrieval]
    I --> K[BM25 Retrieval]

    J --> L[Reciprocal Rank Fusion]
    K --> L

    L --> M[Cross-Encoder Reranking]
    M --> N[Multi-Section Evidence Selection]
    N --> O[Policy Conflict Resolution]

    O --> P[Authorized Evidence Context]
    P --> Q[Gemini LLM]

    Q --> R[Evidence Validation]

    R -->|Verified| S[Answer with Citations]
    R -->|Insufficient support| T[Abstention or Evidence Fallback]

    S --> B
    T --> B
    F --> B
```

### Document Ingestion Architecture

```mermaid
flowchart TD
    A[Policy PDFs] --> B[PDF Text Extraction]
    C[Policy Metadata] --> B

    B --> D[Section-Based Chunking]
    D --> E[Metadata Enrichment]

    E --> F[Embedding Generation]
    E --> G[SQLite Metadata and Permissions]
    E --> H[BM25 Corpus]

    F --> I[Qdrant Vector Database]

    I --> J[Hybrid Retrieval]
    H --> J
    G --> J
```

---

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.13 |
| Frontend | React.js |
| Frontend Build Tool | Vite |
| Backend | FastAPI |
| API Server | Uvicorn |
| Large Language Model | Google Gemini |
| Embedding Model | BAAI/bge-small-en-v1.5 |
| Reranking Model | cross-encoder/ms-marco-MiniLM-L6-v2 |
| Vector Database | Qdrant |
| Relational Database | SQLite |
| Sparse Retrieval | BM25 |
| Rank Fusion | Reciprocal Rank Fusion |
| PDF Processing | PyMuPDF |
| Embedding Framework | Sentence Transformers |
| Data Analysis | Pandas, NumPy |
| Visualization | Matplotlib, Recharts |
| Authentication | API Keys |
| Authorization | Role-Based Access Control |

---
