# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a microservices-based AI-powered KakaoTalk template generation and validation system. The application consists of three main services:

- **Frontend**: Vue 3 + TypeScript SPA (port 3000)
- **Backend**: Spring Boot API (port 8080)
- **AI Service**: FastAPI service (port 8000)

The system uses AI to generate and validate KakaoTalk AlimTalk templates with sophisticated constraint checking and semantic validation.

## Development Commands

### Frontend (Vue 3 + Vite)
```bash
cd front/
npm install          # Install dependencies
npm run dev          # Development server (port 3000)
npm run build        # Production build
npm run type-check   # TypeScript validation
npm run lint         # ESLint + Prettier
npm run format       # Code formatting
```

### Backend (Spring Boot + Gradle)
```bash
cd back/
./gradlew build      # Build + test
./gradlew bootRun    # Development server (port 8080)
./gradlew test       # Run all tests
chmod +x gradlew     # Fix permissions if needed
```

### AI Service (FastAPI + Python)
```bash
cd ai/
python -m venv venv
venv\Scripts\activate    # Windows
source venv/bin/activate # Linux/Mac
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
pytest              # Run tests
```

### Full System
```bash
./deploy.sh         # Complete deployment (Docker-based)
docker-compose up -d    # Start all services
docker-compose logs -f  # View logs
```

## Architecture Overview

### Service Communication
```
Browser → Nginx (port 80) →
├── Static Files (Vue SPA)
├── /api/* → Spring Boot (port 8080)
└── /ai/* → FastAPI (port 8000)
```

### Data Flow
1. Frontend sends requests via Axios with Vue Query for state management
2. Backend handles business logic, JWT auth, and database operations
3. AI Service processes template generation/validation using OpenAI + ChromaDB
4. External integrations: Kakao OAuth2, OpenAI API, ChromaDB vector storage

### Key Dependencies
- **Database**: MySQL (persistent data) + Redis (cache/sessions)
- **Vector DB**: ChromaDB (port 8001) for AI embeddings
- **External APIs**: OpenAI GPT, Kakao OAuth2
- **Infrastructure**: Docker + Nginx reverse proxy

## Core Business Logic

### AI Template Validation Pipeline
The AI service implements a sophisticated multi-stage validation system:

1. **Constraint Validation**: Rule-based validation against KakaoTalk policies
2. **Semantic Validation**: AI-powered content analysis using RAG with ChromaDB
3. **Final Validation**: Comprehensive review combining all validation stages

Key files:
- `ai/validators/validator_pipeline.py` - Main validation orchestration
- `ai/validators/constraint_validator.py` - Rule-based validation
- `ai/validators/semantic_validator.py` - AI-powered validation
- `ai/services/chromadb_service.py` - Vector database operations

### Authentication & Authorization
- **Spring Security** with custom JWT implementation
- **Kakao OAuth2** social login integration
- **Session management** via Redis

Key files:
- `back/src/main/java/com/example/config/SecurityConfig.java`
- `back/src/main/java/com/example/config/JwtTokenProvider.java`
- `back/src/main/java/com/example/service/KakaoService.java`

### Frontend State Management
- **Pinia stores** for application state
- **Vue Query** for server state and caching
- **Vue Router** with auth guards

Key files:
- `front/src/stores/user.ts` - User authentication state
- `front/src/api/index.ts` - HTTP client configuration

## Environment Setup

### Required Services
Before running locally, ensure these services are available:
- **MySQL** (database)
- **Redis** (cache/sessions)
- **ChromaDB** (vector database, port 8001)

### Environment Variables
Copy `.env.example` to `.env` and configure:
- Database connection (MySQL)
- Redis configuration with password
- OpenAI API key
- Kakao OAuth2 credentials
- JWT secret

### Development Workflow
1. Start external services (MySQL, Redis, ChromaDB)
2. Configure environment variables
3. Start services in order: Backend → AI Service → Frontend
4. Access application at http://localhost:3000

## Testing

### Frontend Testing
- **Framework**: Vitest (Vite-native testing)
- **Command**: `npm test`
- **Location**: `front/src/tests/`

### Backend Testing
- **Framework**: JUnit 5 + Spring Boot Test
- **Command**: `./gradlew test`
- **Mocking**: Mockito with subclass support
- **Test profiles**: Uses `application-test.yml`

### AI Service Testing
- **Framework**: pytest + pytest-asyncio
- **Command**: `pytest ai/tests -v`
- **Coverage**: `pytest-cov` for coverage reports
- **Async support**: Built-in async test capabilities

## Deployment

### Production Environment
- **Platform**: Oracle Cloud VM (138.2.119.75)
- **Deployment**: Automated via GitHub Actions CD workflow
- **Strategy**: Docker containerization with host networking
- **Services**: MySQL, Redis, ChromaDB run on host; application services in containers

### CI/CD Pipeline
- **CI**: Path-based filtering, parallel builds for each service
- **CD**: Automated deployment on PR merge to main/develop
- **Health checks**: Automatic service validation post-deployment

### Manual Deployment
```bash
# On production server
cd /home/ubuntu/final_6team_pls_jober
git pull origin main
./deploy.sh
```

## Performance Considerations

### AI Service Optimizations
- **ChromaDB caching** for vector operations
- **Async processing** for concurrent requests
- **Request monitoring** with comprehensive tracking system
- **Connection pooling** for external API calls

### Frontend Optimizations
- **Vite HMR** for fast development
- **Vue Query caching** for server state
- **Component lazy loading** with Vue Router
- **Production builds** with tree-shaking

### Backend Optimizations
- **Redis caching** for session management
- **JPA optimizations** with proper fetch strategies
- **Connection pooling** for database access
- **WebClient** for non-blocking HTTP calls

## Monitoring & Observability

The AI service includes a comprehensive monitoring system:
- **Request tracking** with unique trace IDs
- **Validation analytics** with stage-by-stage metrics
- **Performance monitoring** for response times
- **Real-time dashboard** at `/ai/monitoring/`

Key files:
- `ai/monitoring/request_tracking_middleware.py`
- `ai/monitoring/monitoring_routes.py`