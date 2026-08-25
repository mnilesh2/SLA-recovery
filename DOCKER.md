# Docker Setup Guide

Complete setup to run the entire SLA Recovery Audit System with Docker Compose.

## Prerequisites

- **Docker Desktop** (includes Docker & Docker Compose)
  - Download: https://www.docker.com/products/docker-desktop
  - Requires: 4GB RAM minimum, 2GB free disk space

## Quick Start (One Command!)

### Linux/Mac
```bash
chmod +x start.sh
./start.sh
```

### Windows
```bash
start.bat
```

Or manually:
```bash
docker-compose up
```

---

## What Gets Started

| Service | Port | Role |
|---------|------|------|
| **Backend** | 8000 | FastAPI API server |
| **Frontend** | 8501 | Streamlit web UI |
| **Database** | (local) | SQLite database |

---

## Access the Application

After running the startup script:

- **Frontend UI**: http://localhost:8501
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs

---

## Configuration

### Environment Variables (.env)

Create or edit `.env` file:

```bash
# LLM Configuration
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=your_api_key_here
LLM_MODEL=openai/gpt-4-turbo

# Database
DATABASE_URL=sqlite:///./sla_recovery.db

# Server
API_HOST=0.0.0.0
API_PORT=8000
SECRET_KEY=your-secret-key-here
```

---

## Common Commands

### Start Services
```bash
# Start in background
docker-compose up -d

# Start and view logs
docker-compose up
```

### View Logs
```bash
# All services
docker-compose logs

# Backend only
docker-compose logs -f backend

# Frontend only
docker-compose logs -f frontend

# Last 50 lines
docker-compose logs --tail=50
```

### Stop Services
```bash
# Stop running containers
docker-compose stop

# Stop and remove containers
docker-compose down

# Remove everything including volumes
docker-compose down -v
```

### Rebuild Images
```bash
# Rebuild specific service
docker-compose build backend

# Rebuild all services
docker-compose build --no-cache

# Rebuild and restart
docker-compose up --build
```

### Execute Commands in Container
```bash
# Run command in backend
docker-compose exec backend python -c "import backend"

# Access backend shell
docker-compose exec backend /bin/bash

# Access frontend shell
docker-compose exec frontend /bin/bash
```

---

## Services Details

### Backend Service

```yaml
Service: backend
Image: sla-recovery:backend
Port: 8000
Volumes:
  - ./sla_recovery.db:/app/sla_recovery.db
  - ./uploads:/app/uploads
  - ./backend:/app/backend (for development)
```

**Health Check**: HTTP GET to http://localhost:8000/docs

### Frontend Service

```yaml
Service: frontend
Image: sla-recovery:frontend
Port: 8501
Volumes:
  - ./frontend:/app/frontend (for development)
  - ./uploads:/app/uploads
```

**Health Check**: HTTP GET to http://localhost:8501

---

## Development with Docker

### Hot Reload

Both services support hot reload via volume mounts:

```yaml
volumes:
  - ./backend:/app/backend  # Backend code changes reload
  - ./frontend:/app/frontend # Frontend code changes reload
```

Edit code and changes apply automatically!

### Debug Mode

View real-time logs:
```bash
docker-compose logs -f backend
```

Or attach to a service:
```bash
docker-compose attach backend
```

---

## Troubleshooting

### Port Already in Use

```bash
# Kill process on port 8000
# Windows
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Linux/Mac
lsof -ti:8000 | xargs kill -9
```

### Database Issues

```bash
# Reset database
docker-compose down -v
docker-compose up

# Or just remove db file
rm sla_recovery.db
docker-compose up
```

### Docker Not Starting

```bash
# Check Docker daemon
docker ps

# Start Docker Desktop (if using Docker Desktop)
# Restart the Docker Desktop application
```

### Out of Disk Space

```bash
# Clean up Docker system
docker system prune -a --volumes

# Remove all images
docker image prune -a

# Remove all containers
docker container prune
```

### LLM API Key Issues

```bash
# Check if .env is loaded
docker-compose config | grep OPENROUTER_API_KEY

# Update .env and restart
docker-compose down
docker-compose up
```

---

## Production Deployment

For production, modify `docker-compose.yml`:

```yaml
# Use PostgreSQL instead of SQLite
services:
  db:
    image: postgres:14
    environment:
      POSTGRES_PASSWORD: secure_password
    volumes:
      - postgres_data:/var/lib/postgresql/data

# Use different database URL
backend:
  environment:
    DATABASE_URL: postgresql://user:password@db:5432/sla_recovery

# Scale services
services:
  backend:
    deploy:
      replicas: 3
```

---

## Performance Tips

### Increase Docker Resources
- Open Docker Desktop Settings
- Go to Resources
- Increase CPU and Memory allocation
- Restart Docker

### Optimize Images
```bash
# Use multi-stage builds (already implemented)
# Reduces image size and build time

# Check image sizes
docker images | grep sla-recovery
```

### Enable BuildKit for Faster Builds
```bash
# Set environment variable
export DOCKER_BUILDKIT=1

# Then rebuild
docker-compose build --no-cache
```

---

## Monitoring

### Check Service Status
```bash
docker-compose ps
```

Output example:
```
NAME                 SERVICE    STATUS           PORTS
sla-backend          backend    Up 2 minutes     0.0.0.0:8000->8000/tcp
sla-frontend         frontend   Up 2 minutes     0.0.0.0:8501->8501/tcp
```

### Container Stats
```bash
# View resource usage
docker stats

# Specific container
docker stats sla-backend
```

---

## Cleanup

### Remove Everything
```bash
# Stop and remove all
docker-compose down -v

# Clean Docker system
docker system prune -a --volumes

# Remove project images
docker rmi sla-recovery:backend sla-recovery:frontend
```

---

## Docker Compose Files

- **Dockerfile.backend** - Backend image definition
- **Dockerfile.frontend** - Frontend image definition
- **docker-compose.yml** - Service orchestration
- **.dockerignore** - Files to exclude from build
- **start.sh** - Linux/Mac startup script
- **start.bat** - Windows startup script

---

## Support

For issues:
1. Check logs: `docker-compose logs`
2. Verify .env configuration
3. Ensure ports 8000 and 8501 are available
4. Check Docker daemon is running
5. Verify API keys are valid

---

## One-Line Commands

```bash
# Quick start
docker-compose up -d && echo "✅ Running at http://localhost:8501"

# View live logs
docker-compose logs -f

# Restart services
docker-compose restart

# Check health
docker-compose ps

# Full reset
docker-compose down -v && docker-compose up -d
```

---

## Next Steps

1. Run `./start.sh` (or `start.bat` on Windows)
2. Wait for services to start
3. Open http://localhost:8501
4. Upload SLA document and CSV
5. Watch the magic happen! ✨
