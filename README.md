# Authentication System – React, FastAPI & MongoDB

A complete authentication system supporting traditional email/password authentication and Google Sign-In using OAuth 2.0 and OpenID Connect (OIDC).

This project demonstrates how modern applications authenticate users, manage sessions, issue tokens, and securely authorize API requests.

## 1. Tech Stack

| Technology | Responsibility |
|---|---|
| React + TypeScript | Frontend application |
| FastAPI | Backend authentication APIs |
| MongoDB | User and authentication data |
| OAuth 2.0 | Authorization framework |
| OpenID Connect (OIDC) | User authentication and identity |
| JWT | Token representation |
| bcrypt / Argon2 | Password hashing |
| HTTP-only Cookies | Secure session/token storage |
| Pydantic | Request and response validation |
| Google Identity | Google Sign-In provider |

## 2. Authentication Methods

This application supports two authentication methods.

### A. Traditional Email & Password

Users register using their email and password.

**Registration flow:**

1. User enters email and password.
2. React sends credentials to FastAPI.
3. FastAPI validates the request.
4. Password is hashed using bcrypt or Argon2.
5. User information is saved in MongoDB.
6. Backend returns a successful registration response.

**Login flow:**

1. User enters email and password.
2. React sends credentials to FastAPI.
3. Backend retrieves the user from MongoDB.
4. Backend verifies the password against the stored hash.
5. Backend creates an authenticated session or issues an access token.
6. User can access protected APIs.

Important: Never store plain-text passwords in MongoDB.

### B. Google Sign-In (Passwordless for Your Application)

Users can sign in using their existing Google account without creating a separate password for your application.

Example:

- User opens your application.
- Clicks Continue with Google.
- Google authenticates the user.
- Google shares verified identity information with your backend.
- Your application creates or retrieves the corresponding user account.
- Your application establishes its own authenticated session.

The application never needs access to the user's Google password.

## 3. Understand OAuth 2.0, OIDC and JWT

These three concepts work together, but they solve different problems.

### OAuth 2.0 – Authorization

OAuth 2.0 is an authorization framework.

It allows an application to obtain permission to access resources on behalf of a user.

Example:

You allow an application to access certain Google account information without sharing your Google password.

Important components:

- Resource Owner – User.
- Client – Your React application.
- Authorization Server – Google.
- Resource Server – Google APIs.
- Authorization Code – Temporary code exchanged for tokens.
- Access Token – Used to access protected resources.

### OpenID Connect (OIDC) – Authentication

OIDC is an identity layer built on top of OAuth 2.0.

It answers:

**Who is this user?**

OIDC introduces the ID Token, which contains identity claims.

Example claims:

- `sub` – Unique Google user identifier.
- `email` – User email.
- `email_verified` – Email verification status.
- `name` – User's display name.
- `iss` – Token issuer.
- `aud` – Intended audience.
- `exp` – Token expiration.

Your backend verifies the ID token before trusting these claims.

### JWT – Token Format

JWT stands for JSON Web Token.

It is a compact token format used to represent claims between systems.

A JWT has three parts:

```text
HEADER.PAYLOAD.SIGNATURE
```

Example:

```text
eyJhbGciOiJSUzI1NiJ9.
eyJzdWIiOiIxMjM0NTY3ODkwIn0.
signature
```

The three parts:

1. Header – Algorithm and token type.
2. Payload – Claims and information.
3. Signature – Verifies token integrity and authenticity.

Important:

JWT is not an authentication protocol.

OIDC ID tokens are JWTs. OAuth access tokens may also be JWTs, but they can be opaque tokens too.

Never assume every access token is a JWT.

## 4. How Google Sign-In Actually Works

This is the most important architecture to understand.

Your application uses the OAuth 2.0 Authorization Code Flow with OpenID Connect and PKCE.

### Architecture

```text
                 USER
                   |
                   v
          React + TypeScript
                   |
          Click Google Login
                   |
                   v
          FastAPI /auth/google
                   |
                   v
          Google Authorization
                 Server
                   |
           User authenticates
              with Google
                   |
                   v
          Google redirects with
          Authorization Code
                   |
                   v
          FastAPI Callback
                   |
          Exchange code for tokens
                   |
                   v
          Google Token Endpoint
                   |
          +--------+---------+
          |                  |
       ID Token          Access Token
          |                  |
          v                  v
    Verify identity     Google APIs
          |
          v
    Extract user claims
          |
          v
    Find/Create user
          |
          v
       MongoDB
          |
          v
   Create application session
          |
          v
    HTTP-only Cookie
          |
          v
    React Authenticated
```

### Step-by-step internal working

**Step 1: User clicks Google Login**

React redirects the user to the backend's Google authentication endpoint.

**Step 2: Backend redirects to Google**

FastAPI generates an authorization request containing:

- Client ID.
- Redirect URI.
- Response type: `code`.
- Scope: `openid email profile`.
- State.
- Nonce.
- PKCE code challenge.

**Step 3: Google authenticates the user**

Google handles the actual authentication.

The user may authenticate using their existing Google session or complete Google's login process.

**Step 4: Google returns authorization code**

Google redirects the browser to your registered callback URL.

Example:

```text
https://api.example.com/auth/google/callback?code=ABC123&state=XYZ
```

The backend validates the state parameter.

**Step 5: Exchange authorization code**

FastAPI exchanges the authorization code with Google's token endpoint.

The token response can contain:

- ID Token.
- Access Token.
- Refresh Token (depending on the requested access and consent).

**Step 6: Verify ID Token**

FastAPI validates:

- Signature using Google's published signing keys.
- Issuer.
- Audience (your Google Client ID).
- Expiration.
- Nonce.

Only after verification should your application trust the identity claims.

**Step 7: Find or create user in MongoDB**

Your application checks whether the Google identity already exists.

If not, create a user record.

Example:

```json
{
  "name": "Abhik",
  "email": "user@example.com",
  "provider": "google",
  "provider_user_id": "google-sub-value",
  "email_verified": true,
  "created_at": "2026-12-19T08:00:00Z"
}
```

Use Google's `sub` claim as the stable external identity identifier, rather than relying only on email.

**Step 8: Create your application session**

Your backend establishes its own session.

It can use either:

- Server-side session with an opaque session ID.
- Application-issued JWT access token with a refresh-token strategy.

For this project, an HTTP-only cookie containing a random session ID is a straightforward option.

**Step 9: User accesses protected APIs**

React calls FastAPI endpoints with the session cookie.

FastAPI validates the session and identifies the authenticated user.

## 5. Where Does Each Technology Fit?

| Component | Purpose |
|---|---|
| OAuth 2.0 | Authorization framework |
| OIDC | Authentication and identity |
| Google | Identity provider |
| Authorization Code | Temporary authorization credential |
| ID Token | Proves authenticated identity |
| Access Token | Accesses authorized resources |
| JWT | Token format |
| Session ID | Identifies application session |
| HTTP-only Cookie | Transports session credential |
| MongoDB | Stores application user/session data |

Remember:

Google's ID token is not automatically your application's session token.

Your backend should establish its own application session after verifying Google's identity.

## 6. Suggested Project Structure

```text
authentication-system/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Login.tsx
│   │   │   ├── Register.tsx
│   │   │   └── ProtectedRoute.tsx
│   │   │
│   │   ├── pages/
│   │   │   ├── LoginPage.tsx
│   │   │   ├── RegisterPage.tsx
│   │   │   └── Dashboard.tsx
│   │   │
│   │   ├── services/
│   │   │   └── authService.ts
│   │   │
│   │   ├── context/
│   │   │   └── AuthContext.tsx
│   │   │
│   │   └── App.tsx
│   │
│   └── package.json
│
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   │   └── auth.py
│   │   │
│   │   ├── services/
│   │   │   ├── google_auth.py
│   │   │   └── token_service.py
│   │   │
│   │   ├── models/
│   │   │   └── user.py
│   │   │
│   │   ├── database/
│   │   │   └── mongodb.py
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── security.py
│   │   │
│   │   └── main.py
│   │
│   └── requirements.txt
│
├── .env.example
├── .gitignore
└── README.md
```

## 7. Important API Endpoints

| Method | Endpoint | Responsibility |
|---|---|---|
| POST | `/auth/register` | Register with email/password |
| POST | `/auth/login` | Login with credentials |
| GET | `/auth/google` | Start Google Sign-In |
| GET | `/auth/google/callback` | Handle Google callback |
| GET | `/auth/me` | Get authenticated user |
| POST | `/auth/logout` | End application session |
| POST | `/auth/refresh` | Refresh access token, if using JWT strategy |

## 8. MongoDB Data Model

### Users Collection

```json
{
  "_id": "ObjectId",
  "name": "Abhik",
  "email": "user@example.com",
  "password_hash": null,
  "auth_providers": [
    {
      "provider": "google",
      "provider_user_id": "google-sub-value"
    }
  ],
  "is_active": true,
  "created_at": "datetime"
}
```

For a local account, `password_hash` contains the password hash.

For a Google-only account, it can be null.

### Sessions Collection

If implementing server-side sessions:

```json
{
  "_id": "ObjectId",
  "user_id": "user-object-id",
  "session_id_hash": "hashed-random-session-id",
  "created_at": "datetime",
  "expires_at": "datetime",
  "revoked": false
}
```

Store a hash of the session identifier rather than the raw credential.

## 9. Session vs JWT

These are two different approaches to maintaining authenticated state.

| Feature | Session Authentication | JWT Authentication |
|---|---|---|
| State | Server-side | Claims inside token |
| Storage | Session database | Client-held token |
| API validation | Session lookup | Signature and claims validation |
| Logout | Revoke session | Revoke/expire tokens |
| Scalability | Requires shared session storage | Can validate access tokens locally |
| Revocation | Straightforward | Requires additional strategy |

### Session-based authentication

```text
User Login
    |
    v
Backend validates user
    |
    v
Creates session in MongoDB
    |
    v
Returns session ID cookie
    |
    v
Browser sends cookie with requests
    |
    v
Backend checks session
    |
    v
Allow / Deny
```

### JWT-based authentication

```text
User Login
    |
    v
Backend validates user
    |
    v
Generates access JWT
    |
    v
Client securely stores token
    |
    v
Client sends token with requests
    |
    v
Backend verifies JWT
    |
    v
Allow / Deny
```

For a browser application, consider an HTTP-only Secure cookie strategy with CSRF protection. Do not store long-lived authentication credentials in localStorage.

## 10. Security Best Practices

- Hash passwords using Argon2 or bcrypt.
- Never store plain-text passwords.
- Use HTTPS in production.
- Validate OAuth `state` to prevent CSRF.
- Validate OIDC `nonce` when using ID tokens.
- Use PKCE with Authorization Code Flow.
- Verify Google's ID token signature and claims.
- Restrict redirect URIs.
- Use HTTP-only and Secure cookies.
- Configure appropriate SameSite cookie settings.
- Implement CSRF protection for cookie-authenticated requests.
- Implement session expiration and revocation.
- Rate-limit login endpoints.
- Never expose client secrets in React.
- Never trust unverified JWT payloads.
- Do not use an ID token as an API access token.

## 11. Environment Variables

Example `.env.example`:

```env
# MongoDB
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=authentication_db

# Google OAuth / OIDC
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback

# Application
FRONTEND_URL=http://localhost:5173
BACKEND_URL=http://localhost:8000

# Session
SESSION_SECRET=
SESSION_EXPIRE_MINUTES=60
```

Keep real secrets outside source control.

## 12. Learning Objectives

After completing this project, you should understand:

1. Authentication vs authorization.
2. Traditional credential-based authentication.
3. Password hashing and verification.
4. OAuth 2.0 Authorization Code Flow.
5. OpenID Connect authentication.
6. Google Sign-In integration.
7. ID Token vs Access Token.
8. JWT structure and signature verification.
9. Session-based vs token-based authentication.
10. HTTP-only cookies and CSRF protection.
11. Protected API endpoints in FastAPI.
12. User identity management in MongoDB.

## 13. Official Learning Resources

- OAuth 2.0: https://oauth.net/2/
- OpenID Connect: https://openid.net/developers/how-connect-works/
- Google Identity: https://developers.google.com/identity
- Google OAuth Web Server Flow: https://developers.google.com/identity/protocols/oauth2/web-server
- JWT: https://jwt.io/introduction
- FastAPI Security: https://fastapi.tiangolo.com/tutorial/security/
- MongoDB: https://www.mongodb.com/docs/

---

## Final Architecture Summary

```text
                 AUTHENTICATION SYSTEM
                          |
             +------------+------------+
             |                         |
        LOCAL LOGIN               GOOGLE LOGIN
             |                         |
       Email + Password          OAuth 2.0 Flow
             |                         |
       Password Hashing             OIDC
             |                         |
       Verify Credentials        Verify ID Token
             |                         |
             +------------+------------+
                          |
                   User Management
                          |
                       MongoDB
                          |
                   Application Session
                          |
                  Secure HTTP Cookie
                          |
                  Protected FastAPI APIs
                          |
                    React Dashboard
```

**Core takeaway:**

- Credentials authenticate users locally.
- OAuth 2.0 enables delegated authorization.
- OIDC establishes user identity.
- JWT represents claims in a token.
- Sessions maintain authenticated state.
- MongoDB stores user and session information.

These technologies work together to build a modern authentication system.