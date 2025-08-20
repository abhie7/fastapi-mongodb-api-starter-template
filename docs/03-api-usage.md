# 🔧 API Usage Guide

This comprehensive guide covers how to use the YCW AI API, including authentication, endpoints, and best practices.

## Base Information

- **Base URL**: `http://localhost:8000` (development)
- **API Prefix**: `/api/v1`
- **Content-Type**: `application/json`
- **Documentation**: Available at `/docs` (Swagger) and `/redoc` (ReDoc)

## Authentication

### Authentication Methods

The API supports two authentication methods:

#### 1. JWT Bearer Token (Recommended)
```http
Authorization: Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...
```

#### 2. API Key
```http
X-API-Key: your_api_key_here
```

### Token Lifecycle

1. **Register/Login** → Get `access_token` + `refresh_token`
2. **Use Access Token** → For API calls (15 min expiry)
3. **Refresh Token** → Get new tokens when access token expires
4. **Logout** → Revoke refresh token

## Authentication Endpoints

### 1. User Registration

**POST** `/api/v1/auth/register`

Register a new user account.

**Request Body:**
```json
{
  "email": "user@example.com",
  "username": "johndoe",
  "password": "SecurePass123!",
  "full_name": "John Doe"
}
```

**Password Requirements:**
- Minimum 8 characters
- At least one uppercase letter
- At least one lowercase letter
- At least one digit
- At least one special character

**Response (201 Created):**
```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "def502004a7b8c9d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f",
  "token_type": "bearer",
  "expires_in": 900,
  "user_id": "507f1f77bcf86cd799439011",
  "email": "user@example.com",
  "username": "johndoe",
  "role": "user"
}
```

**Error Responses:**
```json
// 409 Conflict - User already exists
{
  "error": "HTTP Error",
  "detail": "User with this email or username already exists",
  "request_id": "550e8400-e29b-41d4-a716-446655440000"
}

// 422 Validation Error
{
  "error": "Validation Error",
  "detail": [
    {
      "loc": ["body", "password"],
      "msg": "Password must contain at least one uppercase letter",
      "type": "value_error"
    }
  ]
}
```

### 2. User Login

**POST** `/api/v1/auth/login`

Authenticate with email/username and password.

**Request Body:**
```json
{
  "email_or_username": "user@example.com",
  "password": "SecurePass123!"
}
```

**Response (200 OK):**
```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "def502004a7b8c9d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f",
  "token_type": "bearer",
  "expires_in": 900,
  "user_id": "507f1f77bcf86cd799439011",
  "email": "user@example.com",
  "username": "johndoe",
  "role": "user"
}
```

**Error Response (401 Unauthorized):**
```json
{
  "error": "HTTP Error",
  "detail": "Invalid email/username or password",
  "request_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

### 3. Refresh Token

**POST** `/api/v1/auth/refresh`

Refresh access token using refresh token.

**Request Body:**
```json
{
  "refresh_token": "def502004a7b8c9d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f"
}
```

**Response (200 OK):**
```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "abc123004a7b8c9d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f",
  "token_type": "bearer",
  "expires_in": 900,
  "user_id": "507f1f77bcf86cd799439011",
  "email": "user@example.com",
  "username": "johndoe",
  "role": "user"
}
```

**Note:** Each refresh request returns a NEW refresh token. The old one is automatically revoked.

### 4. Get Current User

**GET** `/api/v1/auth/me`

Get current authenticated user information.

**Headers:**
```http
Authorization: Bearer your_access_token
```

**Response (200 OK):**
```json
{
  "id": "507f1f77bcf86cd799439011",
  "email": "user@example.com",
  "username": "johndoe",
  "full_name": "John Doe",
  "role": "user",
  "is_email_verified": false,
  "created_at": "2024-01-01T12:00:00Z",
  "last_login": "2024-01-01T13:30:00Z",
  "quota": {
    "requests_remaining": 995,
    "tokens_remaining": 99500,
    "is_quota_exceeded": false,
    "period_end": "2024-02-01T12:00:00Z"
  }
}
```

### 5. Logout

**POST** `/api/v1/auth/logout`

Logout and revoke current refresh token.

**Request Body:**
```json
{
  "refresh_token": "def502004a7b8c9d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f"
}
```

**Response (200 OK):**
```json
{
  "message": "Successfully logged out"
}
```

### 6. Logout from All Devices

**POST** `/api/v1/auth/logout-all`

Revoke all refresh tokens for the current user.

**Headers:**
```http
Authorization: Bearer your_access_token
```

**Response (200 OK):**
```json
{
  "message": "Successfully logged out from 3 devices"
}
```

## System Endpoints

### Health Check

**GET** `/health`

Check system health status.

**Response (200 OK):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "environment": "DEV",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### Metrics (Optional)

**GET** `/metrics`

Get basic system metrics (if enabled).

**Response (200 OK):**
```json
{
  "app_name": "YCW AI API",
  "version": "1.0.0",
  "environment": "DEV",
  "uptime": "0:45:23"
}
```

## Rate Limiting & Quotas

### Rate Limits by User Role

| Role | Requests/Minute | Quota/Month |
|------|----------------|-------------|
| User | 100 | 1,000 requests |
| Premium | 500 | 10,000 requests |
| Admin | 1,000 | Unlimited |

### Rate Limit Headers

The API returns rate limit information in response headers:

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1640995200
Retry-After: 60
```

### Rate Limit Exceeded

**Response (429 Too Many Requests):**
```json
{
  "error": "HTTP Error",
  "detail": "Rate limit exceeded: 100 per 1 minute",
  "request_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

## Error Handling

### Standard Error Format

All errors follow this format:

```json
{
  "error": "Error Type",
  "detail": "Human-readable error message",
  "request_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

### HTTP Status Codes

| Code | Description |
|------|-------------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request |
| 401 | Unauthorized |
| 403 | Forbidden |
| 404 | Not Found |
| 409 | Conflict |
| 422 | Validation Error |
| 429 | Rate Limited |
| 500 | Internal Server Error |

### Common Errors

#### Authentication Errors
```json
// 401 - Missing token
{
  "error": "HTTP Error",
  "detail": "Authentication required"
}

// 401 - Invalid token
{
  "error": "HTTP Error", 
  "detail": "Invalid authentication credentials"
}

// 401 - Expired token
{
  "error": "HTTP Error",
  "detail": "Token has expired"
}
```

#### Validation Errors
```json
// 422 - Invalid input
{
  "error": "Validation Error",
  "detail": [
    {
      "loc": ["body", "email"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

## Client Implementation Examples

### Python Client

```python
import requests
import json

class YCWAPIClient:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.access_token = None
        self.refresh_token = None
    
    def register(self, email, username, password, full_name=None):
        """Register a new user"""
        response = requests.post(
            f"{self.base_url}/api/v1/auth/register",
            json={
                "email": email,
                "username": username,
                "password": password,
                "full_name": full_name
            }
        )
        
        if response.status_code == 201:
            data = response.json()
            self.access_token = data["access_token"]
            self.refresh_token = data["refresh_token"]
            return data
        else:
            response.raise_for_status()
    
    def login(self, email_or_username, password):
        """Login with email/username and password"""
        response = requests.post(
            f"{self.base_url}/api/v1/auth/login",
            json={
                "email_or_username": email_or_username,
                "password": password
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            self.access_token = data["access_token"]
            self.refresh_token = data["refresh_token"]
            return data
        else:
            response.raise_for_status()
    
    def refresh_tokens(self):
        """Refresh access token"""
        if not self.refresh_token:
            raise ValueError("No refresh token available")
        
        response = requests.post(
            f"{self.base_url}/api/v1/auth/refresh",
            json={"refresh_token": self.refresh_token}
        )
        
        if response.status_code == 200:
            data = response.json()
            self.access_token = data["access_token"]
            self.refresh_token = data["refresh_token"]
            return data
        else:
            response.raise_for_status()
    
    def get_headers(self):
        """Get headers with authorization"""
        if not self.access_token:
            raise ValueError("No access token available")
        
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
    
    def get_current_user(self):
        """Get current user info"""
        response = requests.get(
            f"{self.base_url}/api/v1/auth/me",
            headers=self.get_headers()
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            response.raise_for_status()

# Usage example
client = YCWAPIClient()

# Register
user_data = client.register(
    email="test@example.com",
    username="testuser", 
    password="SecurePass123!",
    full_name="Test User"
)

# Get user info
user_info = client.get_current_user()
print(f"Logged in as: {user_info['username']}")
```

### JavaScript/Node.js Client

```javascript
class YCWAPIClient {
    constructor(baseUrl = 'http://localhost:8000') {
        this.baseUrl = baseUrl;
        this.accessToken = null;
        this.refreshToken = null;
    }
    
    async register(email, username, password, fullName = null) {
        const response = await fetch(`${this.baseUrl}/api/v1/auth/register`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                email,
                username,
                password,
                full_name: fullName
            })
        });
        
        if (response.ok) {
            const data = await response.json();
            this.accessToken = data.access_token;
            this.refreshToken = data.refresh_token;
            return data;
        } else {
            throw new Error(`Registration failed: ${response.status}`);
        }
    }
    
    async login(emailOrUsername, password) {
        const response = await fetch(`${this.baseUrl}/api/v1/auth/login`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                email_or_username: emailOrUsername,
                password
            })
        });
        
        if (response.ok) {
            const data = await response.json();
            this.accessToken = data.access_token;
            this.refreshToken = data.refresh_token;
            return data;
        } else {
            throw new Error(`Login failed: ${response.status}`);
        }
    }
    
    async refreshTokens() {
        if (!this.refreshToken) {
            throw new Error('No refresh token available');
        }
        
        const response = await fetch(`${this.baseUrl}/api/v1/auth/refresh`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                refresh_token: this.refreshToken
            })
        });
        
        if (response.ok) {
            const data = await response.json();
            this.accessToken = data.access_token;
            this.refreshToken = data.refresh_token;
            return data;
        } else {
            throw new Error(`Token refresh failed: ${response.status}`);
        }
    }
    
    getHeaders() {
        if (!this.accessToken) {
            throw new Error('No access token available');
        }
        
        return {
            'Authorization': `Bearer ${this.accessToken}`,
            'Content-Type': 'application/json'
        };
    }
    
    async getCurrentUser() {
        const response = await fetch(`${this.baseUrl}/api/v1/auth/me`, {
            headers: this.getHeaders()
        });
        
        if (response.ok) {
            return await response.json();
        } else {
            throw new Error(`Get user failed: ${response.status}`);
        }
    }
}

// Usage example
const client = new YCWAPIClient();

// Register and login
try {
    const userData = await client.register(
        'test@example.com',
        'testuser',
        'SecurePass123!',
        'Test User'
    );
    
    const userInfo = await client.getCurrentUser();
    console.log(`Logged in as: ${userInfo.username}`);
} catch (error) {
    console.error('Error:', error.message);
}
```

## Best Practices

### 1. Token Management

```javascript
// Automatic token refresh
class TokenManager {
    async makeRequest(url, options = {}) {
        let response = await fetch(url, options);
        
        // If token expired, try refresh
        if (response.status === 401 && this.refreshToken) {
            await this.refreshTokens();
            
            // Retry original request with new token
            options.headers = this.getHeaders();
            response = await fetch(url, options);
        }
        
        return response;
    }
}
```

### 2. Error Handling

```python
def handle_api_response(response):
    """Handle API response with proper error handling"""
    if response.status_code == 200:
        return response.json()
    elif response.status_code == 429:
        # Rate limited - wait and retry
        retry_after = int(response.headers.get('Retry-After', 60))
        time.sleep(retry_after)
        # Retry logic here
    else:
        error_data = response.json()
        raise APIError(
            status_code=response.status_code,
            message=error_data.get('detail', 'Unknown error'),
            request_id=error_data.get('request_id')
        )
```

### 3. Idempotency

For POST requests that should be safe to retry:

```http
POST /api/v1/some-endpoint
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

{
  "data": "your_data_here"
}
```

### 4. Request Correlation

Include request IDs for debugging:

```http
X-Request-ID: 550e8400-e29b-41d4-a716-446655440000
```

---

**Next:** Continue with [Deployment Guide](04-deployment.md)
