# ⚙️ Configuration Guide

This guide covers all configuration options for the YCW AI API system.

## Configuration Overview

The application uses a hierarchical configuration system:
1. **Environment Variables** - Runtime configuration
2. **Pydantic Settings** - Type-safe configuration management
3. **Environment-specific Defaults** - DEV/TEST/PROD presets

## Core Settings

### Application Settings

```bash
# Environment (DEV, TEST, PROD)
APP_ENV=DEV

# Application metadata
APP_NAME="YCW AI API"
APP_VERSION=1.0.0
API_PREFIX=/api/v1
DEBUG=true

# Server configuration
HOST=0.0.0.0
PORT=8000
RELOAD=true      # Auto-reload in development
WORKERS=1        # Number of worker processes
```

### Database Configuration

#### MongoDB Settings
```bash
# Connection string
MONGO_URI=mongodb://localhost:27017
# Or for MongoDB Atlas
MONGO_URI=mongodb+srv://user:pass@cluster.mongodb.net/

# Database name
MONGO_DB=ycw_ai_api

# Connection pool settings
MONGO_MIN_CONNECTIONS=10
MONGO_MAX_CONNECTIONS=100
```

#### Redis Settings
```bash
# Redis connection
REDIS_URL=redis://localhost:6379/0
# Or with authentication
REDIS_URL=redis://user:pass@localhost:6379/0

# Connection pool
REDIS_MAX_CONNECTIONS=100
```

### Authentication & Security

#### JWT Configuration
```bash
# Algorithm (RS256 recommended for production)
JWT_ALGORITHM=RS256

# Token issuer and audience
JWT_ISSUER=ycw-api
JWT_AUDIENCE=ycw-client

# Token lifetimes (seconds)
ACCESS_TOKEN_TTL=900        # 15 minutes
REFRESH_TOKEN_TTL=2592000   # 30 days

# RSA Keys (see key generation section)
JWT_PUBLIC_KEY="-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END PUBLIC KEY-----"

JWT_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----
MIIEvgIBADANBgkqhkiG9w0BAQEFAASCBKgwggSkAgEA...
-----END PRIVATE KEY-----"
```

#### Rate Limiting
```bash
# Base rate limit (requests per minute)
API_RATE_LIMIT_PER_MINUTE=100

# Burst allowance
API_RATE_LIMIT_BURST=10
```

#### CORS Configuration
```bash
# Allowed origins (comma-separated)
ALLOWED_CORS_ORIGINS=http://localhost:3000,http://localhost:5173,https://yourdomain.com

# Allowed methods
ALLOWED_CORS_METHODS=GET,POST,PUT,DELETE,PATCH,OPTIONS

# Allowed headers
ALLOWED_CORS_HEADERS=*
```

#### Security Headers
```bash
# HSTS max age (seconds)
SECURITY_HSTS_MAX_AGE=31536000

# Content Security Policy
SECURITY_CSP_POLICY="default-src 'self'; script-src 'self' 'unsafe-inline'"
```

### AI Provider Configuration

```bash
# AI provider selection
AI_PROVIDER=openai

# OpenAI settings
OPENAI_API_KEY=sk-your-openai-api-key
OPENAI_MODEL=gpt-4o-mini
OPENAI_MAX_TOKENS=4096
```

### Logging Configuration

```bash
# Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
LOG_LEVEL=INFO

# Log format (json, console)
LOG_FORMAT=json
```

### Background Processing

```bash
# Worker configuration
MAX_WORKERS=4
TASK_TIMEOUT=300
```

### File Storage (Optional)

```bash
# S3 configuration
S3_BUCKET=ycw-ai-storage
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
AWS_REGION=us-east-1
```

### Monitoring

```bash
# Enable metrics endpoint
ENABLE_METRICS=true
METRICS_PATH=/metrics
HEALTH_CHECK_PATH=/health
```

## Environment-Specific Configuration

### Development Environment
```bash
APP_ENV=DEV
DEBUG=true
RELOAD=true
WORKERS=1
LOG_LEVEL=DEBUG
LOG_FORMAT=console
```

### Testing Environment
```bash
APP_ENV=TEST
DEBUG=false
RELOAD=false
WORKERS=1
MONGO_DB=ycw_ai_api_test
LOG_LEVEL=WARNING
```

### Production Environment
```bash
APP_ENV=PROD
DEBUG=false
RELOAD=false
WORKERS=4
LOG_LEVEL=INFO
LOG_FORMAT=json
ENABLE_METRICS=true
```

## JWT Key Management

### Key Generation

#### Production Keys (Recommended)
```bash
# Generate 2048-bit RSA key pair
openssl genrsa -out private_key.pem 2048
openssl rsa -in private_key.pem -pubout -out public_key.pem

# For enhanced security, use 4096-bit keys
openssl genrsa -out private_key.pem 4096
openssl rsa -in private_key.pem -pubout -out public_key.pem
```

#### Key Rotation
```bash
# 1. Generate new key pair
openssl genrsa -out new_private_key.pem 2048
openssl rsa -in new_private_key.pem -pubout -out new_public_key.pem

# 2. Update application with new private key
# 3. Keep old public key for token verification during transition
# 4. Remove old key after token expiration
```

### Key Storage Best Practices

#### Environment Variables
```bash
# Single-line format (for .env files)
JWT_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\nMIIEvgIBADANBgkqhkiG...\n-----END PRIVATE KEY-----"

# Multi-line format (for shell export)
export JWT_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----
MIIEvgIBADANBgkqhkiG9w0BAQEFAASCBKgwggSkAgEA...
-----END PRIVATE KEY-----"
```

#### Secret Management
```bash
# AWS Secrets Manager
JWT_PRIVATE_KEY_SECRET_ARN=arn:aws:secretsmanager:region:account:secret:jwt-private-key

# Azure Key Vault
JWT_PRIVATE_KEY_VAULT_URL=https://vault.vault.azure.net/secrets/jwt-private-key

# HashiCorp Vault
JWT_PRIVATE_KEY_VAULT_PATH=secret/jwt/private-key
```

## Rate Limiting Configuration

### User Role Multipliers

The system applies different rate limits based on user roles:

```python
# Configuration in code
RATE_LIMIT_MULTIPLIERS = {
    "user": 1,      # Base rate
    "premium": 5,   # 5x base rate
    "admin": 10     # 10x base rate
}
```

### Custom Rate Limits

You can configure endpoint-specific limits:

```python
# In your route handlers
@app.get("/api/v1/expensive-endpoint")
@limiter.limit("10/minute")  # Override default limit
async def expensive_endpoint():
    pass
```

## Database Configuration

### MongoDB Indexes

The application automatically creates these indexes:

```python
# User collection indexes
{"email": 1}                 # Unique
{"username": 1}              # Unique  
{"api_key_hash": 1}         # Unique, sparse
{"created_at": -1}          # Sorting
{"status": 1, "role": 1}    # Filtering

# Refresh token collection indexes  
{"token_hash": 1}           # Unique
{"jti": 1}                  # Unique
{"user_id": 1}              # User lookup
{"expires_at": 1}           # TTL index
{"is_revoked": 1, "expires_at": 1}  # Active token lookup
```

### Connection Pool Tuning

```bash
# Adjust based on your load
MONGO_MIN_CONNECTIONS=10    # Always-open connections
MONGO_MAX_CONNECTIONS=100   # Peak connections

# For high-traffic applications
MONGO_MIN_CONNECTIONS=50
MONGO_MAX_CONNECTIONS=500
```

## Security Configuration

### Password Policy

The system enforces these password requirements:

```python
# Minimum requirements (configurable in code)
MIN_LENGTH = 8
REQUIRE_UPPERCASE = True
REQUIRE_LOWERCASE = True  
REQUIRE_DIGITS = True
REQUIRE_SPECIAL_CHARS = True
ALLOWED_SPECIAL_CHARS = "!@#$%^&*()_+-=[]{}|;:,.<>?"
```

### API Key Configuration

```python
# API key generation settings
API_KEY_LENGTH = 32         # URL-safe characters
API_KEY_ENTROPY = 256       # Bits of entropy
```

## Advanced Configuration

### Custom Middleware Configuration

```python
# In app/main.py - middleware order is important
MIDDLEWARE_STACK = [
    SecurityHeadersMiddleware,      # First - security headers
    RequestIDMiddleware,            # Request correlation
    RequestLoggingMiddleware,       # Request logging
    AuthenticationMiddleware,       # Authentication
    RateLimitMiddleware,           # Rate limiting
    IdempotencyMiddleware,         # Last - idempotency
]
```

### Logging Configuration

```python
# Structured logging setup
LOGGING_CONFIG = {
    "processors": [
        "stdlib.filter_by_level",
        "stdlib.add_logger_name", 
        "stdlib.add_log_level",
        "processors.TimeStamper",
        "processors.JSONRenderer"  # or ConsoleRenderer for dev
    ],
    "logger_factory": "stdlib.LoggerFactory",
    "cache_logger_on_first_use": True
}
```

### Health Check Configuration

```python
# Health check dependencies
HEALTH_CHECKS = [
    ("database", check_mongodb_connection),
    ("redis", check_redis_connection),
    ("disk_space", check_disk_space)
]
```

## Configuration Validation

The application validates configuration on startup:

```python
# Validation rules in settings.py
@validator('MONGO_URI')
def validate_mongo_uri(cls, v):
    if not v.startswith(('mongodb://', 'mongodb+srv://')):
        raise ValueError('Invalid MongoDB URI format')
    return v

@validator('JWT_PUBLIC_KEY')
def validate_jwt_public_key(cls, v):
    if not v.startswith('-----BEGIN PUBLIC KEY-----'):
        raise ValueError('Invalid JWT public key format')
    return v
```

## Configuration Examples

### Minimal Development Setup
```bash
APP_ENV=DEV
MONGO_URI=mongodb://localhost:27017
REDIS_URL=redis://localhost:6379/0
JWT_PUBLIC_KEY="<your-public-key>"
JWT_PRIVATE_KEY="<your-private-key>"
```

### Production Setup with SSL
```bash
APP_ENV=PROD
MONGO_URI=mongodb+srv://user:pass@cluster.mongodb.net/prod_db?ssl=true
REDIS_URL=rediss://user:pass@redis-prod:6380/0
ALLOWED_CORS_ORIGINS=https://yourdomain.com
SECURITY_HSTS_MAX_AGE=31536000
```

### High-Performance Setup
```bash
WORKERS=8
MONGO_MIN_CONNECTIONS=50
MONGO_MAX_CONNECTIONS=500
REDIS_MAX_CONNECTIONS=200
API_RATE_LIMIT_PER_MINUTE=1000
```

## Configuration Testing

Test your configuration with:

```bash
# Validate settings
python -c "from app.config.settings import settings; print('Config valid')"

# Test database connection
python -c "import asyncio; from app.db.mongo import database; asyncio.run(database.connect())"

# Test JWT keys
python -c "from app.services.auth import AuthService; print('JWT config valid')"
```

## Troubleshooting Configuration

### Common Issues

1. **JWT Key Format Errors**
   - Ensure proper newline characters (`\n`)
   - Include BEGIN/END markers
   - No extra spaces or characters

2. **Database Connection Issues**
   - Check MongoDB service status
   - Verify connection string format
   - Test network connectivity

3. **CORS Issues**
   - Verify origin URLs match exactly
   - Include protocol (http/https)
   - Check for trailing slashes

4. **Rate Limiting Not Working**
   - Verify Redis connection
   - Check rate limit configuration
   - Ensure middleware order is correct

---

**Next:** Continue with [API Usage Guide](03-api-usage.md)
