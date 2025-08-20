# 🚀 Production Deployment Guide

This guide covers deploying the YCW AI API to production environments.

## Pre-deployment Checklist

### Security
- [ ] Generate unique RSA key pairs for JWT signing
- [ ] Set strong passwords for all database connections
- [ ] Configure proper CORS origins (no wildcards)
- [ ] Enable HTTPS with valid SSL certificates
- [ ] Set secure environment variables
- [ ] Enable security headers (HSTS, CSP)
- [ ] Configure rate limiting appropriate for your traffic

### Infrastructure
- [ ] Set up MongoDB cluster with replica sets
- [ ] Configure Redis for caching and rate limiting
- [ ] Set up load balancer (nginx/HAProxy)
- [ ] Configure monitoring and logging
- [ ] Set up backup strategies
- [ ] Configure auto-scaling policies

### Application
- [ ] Set APP_ENV=PROD
- [ ] Disable DEBUG mode
- [ ] Set appropriate worker count
- [ ] Configure proper logging levels
- [ ] Set up health checks
- [ ] Configure metrics collection

## Deployment Options

### Option 1: Docker Deployment

#### Build the Docker Image
```dockerfile
# Dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/
COPY .env .

# Create non-root user
RUN useradd --create-home --shell /bin/bash app_user
RUN chown -R app_user:app_user /app
USER app_user

EXPOSE 8000

CMD ["python", "-m", "app.main"]
```

#### Build and Run
```bash
# Build image
docker build -t ycw-ai-api:latest .

# Run container
docker run -d \
  --name ycw-api \
  -p 8000:8000 \
  --env-file .env.prod \
  ycw-ai-api:latest
```

#### Docker Compose for Production
```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - APP_ENV=PROD
      - MONGO_URI=mongodb://mongo:27017/ycw_ai_api
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - mongo
      - redis
    restart: unless-stopped
    deploy:
      replicas: 3
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  mongo:
    image: mongo:7
    volumes:
      - mongo_data:/data/db
    environment:
      - MONGO_INITDB_ROOT_USERNAME=admin
      - MONGO_INITDB_ROOT_PASSWORD=secure_password
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
    restart: unless-stopped

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/nginx/ssl
    depends_on:
      - api
    restart: unless-stopped

volumes:
  mongo_data:
  redis_data:
```

### Option 2: Kubernetes Deployment

#### Kubernetes Manifests

**Namespace**
```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ycw-api
```

**ConfigMap**
```yaml
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ycw-api-config
  namespace: ycw-api
data:
  APP_ENV: "PROD"
  API_PREFIX: "/api/v1"
  LOG_LEVEL: "INFO"
  MONGO_DB: "ycw_ai_api"
```

**Secret**
```yaml
# secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: ycw-api-secrets
  namespace: ycw-api
type: Opaque
data:
  JWT_PRIVATE_KEY: <base64-encoded-private-key>
  JWT_PUBLIC_KEY: <base64-encoded-public-key>
  MONGO_URI: <base64-encoded-mongo-uri>
  REDIS_URL: <base64-encoded-redis-url>
```

**Deployment**
```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ycw-api
  namespace: ycw-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: ycw-api
  template:
    metadata:
      labels:
        app: ycw-api
    spec:
      containers:
      - name: api
        image: ycw-ai-api:latest
        ports:
        - containerPort: 8000
        env:
        - name: APP_ENV
          valueFrom:
            configMapKeyRef:
              name: ycw-api-config
              key: APP_ENV
        - name: JWT_PRIVATE_KEY
          valueFrom:
            secretKeyRef:
              name: ycw-api-secrets
              key: JWT_PRIVATE_KEY
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
```

**Service**
```yaml
# service.yaml
apiVersion: v1
kind: Service
metadata:
  name: ycw-api-service
  namespace: ycw-api
spec:
  selector:
    app: ycw-api
  ports:
  - port: 80
    targetPort: 8000
  type: ClusterIP
```

**Ingress**
```yaml
# ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: ycw-api-ingress
  namespace: ycw-api
  annotations:
    nginx.ingress.kubernetes.io/rate-limit: "100"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
spec:
  tls:
  - hosts:
    - api.yourdomain.com
    secretName: ycw-api-tls
  rules:
  - host: api.yourdomain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: ycw-api-service
            port:
              number: 80
```

### Option 3: Cloud Platform Deployment

#### AWS ECS with Fargate

**Task Definition**
```json
{
  "family": "ycw-api",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "executionRoleArn": "arn:aws:iam::account:role/ecsTaskExecutionRole",
  "containerDefinitions": [
    {
      "name": "ycw-api",
      "image": "your-account.dkr.ecr.region.amazonaws.com/ycw-ai-api:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "APP_ENV",
          "value": "PROD"
        }
      ],
      "secrets": [
        {
          "name": "JWT_PRIVATE_KEY",
          "valueFrom": "arn:aws:secretsmanager:region:account:secret:ycw-api/jwt-private-key"
        }
      ],
      "healthCheck": {
        "command": ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"],
        "interval": 30,
        "timeout": 5,
        "retries": 3
      },
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/ycw-api",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

#### Google Cloud Run

```yaml
# service.yaml
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: ycw-api
  annotations:
    run.googleapis.com/ingress: all
    run.googleapis.com/execution-environment: gen2
spec:
  template:
    metadata:
      annotations:
        autoscaling.knative.dev/maxScale: "10"
        run.googleapis.com/cpu-throttling: "false"
    spec:
      containerConcurrency: 100
      containers:
      - image: gcr.io/PROJECT_ID/ycw-ai-api:latest
        ports:
        - containerPort: 8000
        env:
        - name: APP_ENV
          value: "PROD"
        resources:
          limits:
            cpu: "2"
            memory: "2Gi"
```

## Nginx Configuration

```nginx
# nginx.conf
upstream ycw_api {
    least_conn;
    server api:8000 max_fails=3 fail_timeout=30s;
}

server {
    listen 80;
    server_name api.yourdomain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;

    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options DENY always;
    add_header X-Content-Type-Options nosniff always;

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req zone=api burst=20 nodelay;

    location / {
        proxy_pass http://ycw_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    location /health {
        proxy_pass http://ycw_api;
        access_log off;
    }
}
```

## Environment Configuration for Production

```bash
# .env.prod
APP_ENV=PROD
DEBUG=false
WORKERS=4

# Use strong, unique values
MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/ycw_ai_api?retryWrites=true&w=majority
REDIS_URL=rediss://username:password@redis-cluster:6380/0

# Generate your own RSA keys
JWT_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\n[Your private key here]\n-----END PRIVATE KEY-----"
JWT_PUBLIC_KEY="-----BEGIN PUBLIC KEY-----\n[Your public key here]\n-----END PUBLIC KEY-----"

# Specific CORS origins
ALLOWED_CORS_ORIGINS=["https://yourdomain.com","https://app.yourdomain.com"]

# Production rate limits
API_RATE_LIMIT_PER_MINUTE=1000

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

## Monitoring and Observability

### Health Checks

```python
# Enhanced health check
@app.get("/health/live")
async def liveness():
    return {"status": "alive"}

@app.get("/health/ready")
async def readiness():
    # Check database connectivity
    # Check Redis connectivity
    # Check external dependencies
    return {"status": "ready", "checks": {...}}
```

### Metrics Collection

```python
# Prometheus metrics
from prometheus_client import Counter, Histogram, generate_latest

request_count = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint'])
request_duration = Histogram('http_request_duration_seconds', 'HTTP request duration')

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

### Logging

```python
# Structured logging for production
import structlog

logger = structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer()
    ]
)
```

## Scaling Considerations

### Horizontal Scaling
- Use load balancers (ALB, nginx, HAProxy)
- Implement stateless session management
- Use external caches (Redis) for shared state

### Database Scaling
- MongoDB replica sets for read scaling
- Sharding for write scaling
- Connection pooling optimization

### Performance Optimization
- Enable gzip compression
- Use CDN for static assets
- Implement database query optimization
- Cache frequently accessed data

### Auto-scaling Rules
```yaml
# Kubernetes HPA
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: ycw-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: ycw-api
  minReplicas: 3
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

## Security Best Practices

### Network Security
- Use private subnets for databases
- Implement security groups/firewall rules
- Enable VPC/network segmentation
- Use SSL/TLS everywhere

### Application Security
- Regular security updates
- Dependency vulnerability scanning
- Input validation and sanitization
- Rate limiting and DDoS protection

### Secrets Management
- Use cloud-native secret managers
- Rotate secrets regularly
- Never commit secrets to version control
- Use least-privilege access

### Monitoring & Alerting
- Set up error rate alerts
- Monitor response time degradation
- Track authentication failures
- Monitor resource utilization

---

**Previous:** [API Usage Guide](03-api-usage.md)
