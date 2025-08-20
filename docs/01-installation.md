# 📋 Installation & Setup Guide

This guide will walk you through setting up the YCW AI API system from scratch.

## Prerequisites

Before starting, ensure you have the following installed:

- **Python 3.12+** - [Download Python](https://python.org/downloads)
- **MongoDB 7.0+** - [MongoDB Installation](https://docs.mongodb.com/manual/installation/)
- **Redis 7.0+** - [Redis Installation](https://redis.io/download)
- **Git** - [Git Installation](https://git-scm.com/downloads)

## Step 1: Clone Repository

```bash
git clone <your-repository-url>
cd ycw
```

## Step 2: Python Environment Setup

### Option A: Using Virtual Environment (Recommended)
```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Option B: Using Conda
```bash
conda create -n ycw-api python=3.12
conda activate ycw-api
pip install -r requirements.txt
```

## Step 3: Environment Configuration

### Copy Environment Template
```bash
cp .env.example .env
```

### Edit Configuration
Open `.env` file and configure the following:

```bash
# Application Settings
APP_ENV=DEV
APP_NAME="YCW AI API"
DEBUG=true
HOST=0.0.0.0
PORT=8000

# Database Configuration
MONGO_URI=mongodb://localhost:27017
MONGO_DB=ycw_ai_api

# Redis Configuration  
REDIS_URL=redis://localhost:6379/0

# JWT Configuration (Generate your own keys!)
JWT_ALGORITHM=RS256
JWT_ISSUER=ycw-api
JWT_AUDIENCE=ycw-client
ACCESS_TOKEN_TTL=900
REFRESH_TOKEN_TTL=2592000

# Generate JWT keys (see next step)
JWT_PUBLIC_KEY="your-public-key-here"
JWT_PRIVATE_KEY="your-private-key-here"

# CORS Settings
ALLOWED_CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```

## Step 4: Generate JWT Keys

### For Development (Quick Setup)
Use the provided example keys in `.env.example` (NOT for production!)

### For Production (Required)
```bash
# Generate RSA private key
openssl genrsa -out private_key.pem 2048

# Generate public key from private key
openssl rsa -in private_key.pem -pubout -out public_key.pem

# View keys for environment variables
echo "Private Key:"
cat private_key.pem

echo "Public Key:"
cat public_key.pem
```

Copy the keys (including `-----BEGIN/END-----` lines) to your `.env` file.

### Alternative: Use Online Key Generator
For development only, you can use: [JWT Key Generator](https://travistidwell.com/jsencrypt/demo/)

## Step 5: Database Setup

### Start MongoDB
```bash
# Using MongoDB service
sudo systemctl start mongod

# Or using Docker
docker run -d --name mongodb -p 27017:27017 mongo:7

# Verify connection
mongosh --eval "db.adminCommand('ping')"
```

### Start Redis
```bash
# Using Redis service
sudo systemctl start redis

# Or using Docker
docker run -d --name redis -p 6379:6379 redis:7-alpine

# Verify connection
redis-cli ping
```

## Step 6: Initialize Database

The application will automatically create indexes and collections on startup, but you can verify the setup:

```python
# Optional: Run this Python script to test DB connection
import asyncio
from app.db.mongo import database

async def test_connection():
    await database.connect()
    print("Database connected successfully!")
    await database.disconnect()

asyncio.run(test_connection())
```

## Step 7: Run Application

### Development Mode
```bash
# Using Python directly
python -m app.main

# Or using uvicorn directly
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Production Mode
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## Step 8: Verify Installation

### Check Health Endpoint
```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "environment": "DEV",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### Access API Documentation
Open your browser and visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Test Authentication
```bash
# Register a new user
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "username": "testuser",
    "password": "TestPass123!",
    "full_name": "Test User"
  }'
```

## Docker Setup (Alternative)

### Using Docker Compose
```bash
# Create docker-compose.yml (see main README)
docker-compose up -d

# View logs
docker-compose logs -f api
```

### Using Individual Containers
```bash
# Start dependencies
docker run -d --name mongo -p 27017:27017 mongo:7
docker run -d --name redis -p 6379:6379 redis:7-alpine

# Build and run API
docker build -t ycw-api .
docker run -d --name api -p 8000:8000 \
  --link mongo:mongo \
  --link redis:redis \
  -e MONGO_URI=mongodb://mongo:27017/ycw_ai_api \
  -e REDIS_URL=redis://redis:6379/0 \
  ycw-api
```

## Troubleshooting

### Common Issues

#### MongoDB Connection Error
```bash
# Check MongoDB status
sudo systemctl status mongod

# Check MongoDB logs
tail -f /var/log/mongodb/mongod.log

# Test connection
mongosh --host localhost --port 27017
```

#### Redis Connection Error
```bash
# Check Redis status
sudo systemctl status redis

# Test connection
redis-cli ping
```

#### Port Already in Use
```bash
# Find process using port 8000
lsof -i :8000

# Kill process
kill -9 <PID>
```

#### JWT Key Issues
- Ensure keys are properly formatted with newlines
- Keys should include `-----BEGIN/END-----` headers
- Use single quotes in environment files for multiline keys

#### Permission Errors
```bash
# Fix Python permissions
chmod +x -R venv/

# Fix file permissions
chmod 644 .env
```

### Development Tips

#### Hot Reload Issues
```bash
# Use uvicorn directly for better reload
uvicorn app.main:app --reload --reload-dir app
```

#### Database Reset
```bash
# Connect to MongoDB
mongosh

# Switch to your database
use ycw_ai_api

# Drop all collections
db.dropDatabase()
```

#### View Logs
```bash
# Follow application logs
tail -f logs/app.log

# Or use structured logging
python -c "import structlog; print('Logging configured')"
```

## Next Steps

1. **Read the API Documentation** - Check out `/docs` endpoint
2. **Configure Security** - Set up proper JWT keys for production
3. **Set up Monitoring** - Configure logging and metrics
4. **Deploy to Production** - Follow the production deployment guide
5. **Run Tests** - Execute the test suite to ensure everything works

## Getting Help

If you encounter issues:

1. Check the logs for error messages
2. Verify all dependencies are installed and running
3. Ensure environment variables are properly set
4. Review the troubleshooting section above
5. Create an issue on GitHub with detailed error information

---

**Next:** Continue with [Configuration Guide](02-configuration.md)
