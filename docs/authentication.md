# Authentication and Account Management

This document describes the authentication system and account-management endpoints of the To-do Manager API.

All authentication endpoints are available under:

`/api/v1/auth/`

## 1. Authentication Overview

The application uses email and password authentication with JSON Web Tokens (JWT).

The custom user model uses email as its unique login identifier. Usernames are not used.

### JWT Configuration

| Setting | Value |
|---|---|
| Authentication method | JWT |
| Token type | Bearer |
| Access token lifetime | 15 minutes |
| Refresh token lifetime | 7 days |
| Refresh token rotation | Enabled |
| Blacklist after rotation | Enabled |
| Signing algorithm | HS256 |

For authenticated requests, include the access token in the HTTP Authorization header:

    Authorization: Bearer <access_token>

The access token is used to authenticate API requests. The refresh token is used to obtain new tokens when the current access token expires.

## 2. Authentication Endpoints

| Method | Endpoint | Authentication | Description |
|---|---|---|---|
| POST | `/register/` | Public | Register a new account |
| POST | `/login/` | Public | Authenticate and obtain tokens |
| POST | `/token/refresh/` | Public | Refresh JWT tokens |
| POST | `/logout/` | Required | Blacklist a refresh token |
| GET | `/profile/` | Required | Retrieve the user's profile |
| PUT/PATCH | `/profile/` | Required | Update the user's profile |
| POST | `/email/verification/request/` | Required | Request an email verification code |
| POST | `/email/verification/confirm/` | Required | Verify the email address |
| POST | `/password/change/` | Required | Change the current password |
| POST | `/password/reset/request/` | Public | Request a password reset link |
| POST | `/password/reset/confirm/` | Public | Reset the password |
| DELETE | `/user/delete/` | Required | Delete the authenticated account |

## 3. User Registration

**Endpoint**

    POST /api/v1/auth/register/

Registration is publicly accessible and creates a new user account.

### Request Body

    {
        "email": "user@example.com",
        "password": "StrongPassword123!",
        "confirm_password": "StrongPassword123!",
        "first_name": "John",
        "last_name": "Doe"
    }

### Validation Rules

- Email is required and must be unique.
- First name is required.
- Last name is optional.
- Password must contain at least 8 characters.
- Password must pass the configured Django password validators.
- Password confirmation must match the password.
- The email address cannot be included in the password.

Passwords are stored using Django's password-hashing mechanism.

### Successful Response

**HTTP 201 Created**

    {
        "id": "user-uuid",
        "email": "user@example.com",
        "first_name": "John",
        "last_name": "Doe"
    }

The password and password confirmation are never included in the response.

## 4. User Login

**Endpoint**

    POST /api/v1/auth/login/

Users authenticate using their email address and password.

### Request Body

    {
        "email": "user@example.com",
        "password": "StrongPassword123!"
    }

### Successful Response

**HTTP 200 OK**

    {
        "refresh": "<refresh_token>",
        "access": "<access_token>"
    }

The returned tokens are used for subsequent authenticated requests.

## 5. Refresh Tokens

**Endpoint**

    POST /api/v1/auth/token/refresh/

This endpoint uses Simple JWT's token refresh functionality.

### Request Body

    {
        "refresh": "<refresh_token>"
    }

With refresh-token rotation enabled, a successful refresh generates a new refresh token and access token. The previous refresh token is blacklisted.

The client should replace its stored refresh token with the newly returned token.

## 6. User Logout

**Endpoint**

    POST /api/v1/auth/logout/

This endpoint requires authentication using a valid access token.

### Request Headers

    Authorization: Bearer <access_token>

### Request Body

    {
        "refresh": "<refresh_token>"
    }

The API validates that the provided refresh token belongs to the authenticated user and then blacklists it.

**Successful Response: HTTP 200 OK**

The logout endpoint does not return a response body.

## 7. Email Verification

Email verification is implemented using a temporary verification code stored in Redis.

Only authenticated users can request or confirm verification codes.

### 7.1 Request Verification Code

**Endpoint**

    POST /api/v1/auth/email/verification/request/

No request body is required.

The verification service generates a random code and queues an email-delivery task using Celery.

### Verification Configuration

| Setting | Value |
|---|---|
| Code length | 6 characters |
| Allowed characters | Uppercase English letters and digits |
| Code expiration | 5 minutes |
| Resend cooldown | 120 seconds |
| Maximum failed attempts | 5 |
| Verification lock duration | 10 seconds |

The verification code is hashed using HMAC-SHA256 with the Django secret key before being stored in Redis.

The original code is sent to the user by email through a Celery task.

**Successful Response: HTTP 202 Accepted**

    {
        "detail": "Verification code sent successfully."
    }

A new request cannot be made while the resend cooldown is active.

### 7.2 Confirm Verification Code

**Endpoint**

    POST /api/v1/auth/email/verification/confirm/

### Request Body

    {
        "code": "A1B2C3"
    }

The service:

1. Checks whether the user's email is already verified.
2. Retrieves the stored verification-code hash from Redis.
3. Checks the expiration and failed-attempt limit.
4. Hashes the submitted code and compares it securely with the stored hash.
5. Marks the user's email as verified if the code is valid.
6. Deletes the verification data from Redis.

A short-lived Redis lock prevents concurrent verification attempts for the same user.

**Successful Response: HTTP 200 OK**

The response includes a success message and the user's profile.

    {
        "detail": "Email verified successfully.",
        "profile": {
            "id": "profile-uuid",
            "user": {
                "id": "user-uuid",
                "email": "user@example.com",
                "first_name": "John",
                "last_name": "Doe",
                "is_email_verified": true
            }
        }
    }

## 8. Password Management

### 8.1 Change Password

**Endpoint**

    POST /api/v1/auth/password/change/

This endpoint requires authentication.

### Request Body

    {
        "current_password": "OldPassword123!",
        "new_password": "NewPassword123!",
        "confirm_new_password": "NewPassword123!"
    }

### Validation Rules

- The current password must be correct.
- The new password must pass the configured password validators.
- The new password must differ from the current password.
- Password confirmation must match the new password.

After successfully changing the password, all outstanding refresh tokens belonging to the user are blacklisted.

**Successful Response: HTTP 200 OK**

    {
        "detail": "Password changed successfully."
    }

### 8.2 Request Password Reset

**Endpoint**

    POST /api/v1/auth/password/reset/request/

This endpoint is publicly accessible.

### Request Body

    {
        "email": "user@example.com"
    }

If an active account exists with the provided email address, the system generates a password-reset link and queues an email-delivery task through Celery.

The response does not reveal whether the provided email belongs to an existing account.

**Successful Response: HTTP 202 Accepted**

    {
        "detail": "If an account exists with this email, a password reset link will be sent."
    }

### 8.3 Confirm Password Reset

**Endpoint**

    POST /api/v1/auth/password/reset/confirm/

The password-reset link contains two parameters:

- `uid`: A URL-safe encoded user UUID.
- `token`: A Django-generated password-reset token.

The link is generated using the configured frontend URL.

### Request Body

    {
        "uid": "<encoded_user_id>",
        "token": "<reset_token>",
        "new_password": "NewPassword123!",
        "confirm_new_password": "NewPassword123!"
    }

### Validation and Security

- The UID must decode into a valid UUID.
- The user must exist and be active.
- The reset token must be valid and not expired.
- The new password must pass the configured password validators.
- Password confirmation must match.

The reset token uses Django's `PasswordResetTokenGenerator`.

The configured expiration time is:

    PASSWORD_RESET_TIMEOUT = 600

This means the password-reset token is valid for 10 minutes.

After a successful reset, all outstanding refresh tokens belonging to the user are blacklisted.

**Successful Response: HTTP 200 OK**

    {
        "detail": "Password reset successfully."
    }

## 9. User Profile Management

**Endpoint**

    GET /api/v1/auth/profile/
    PUT /api/v1/auth/profile/
    PATCH /api/v1/auth/profile/

All profile operations require authentication.

Each authenticated user can retrieve and update their own profile.

### Profile Fields

| Field | Description |
|---|---|
| `id` | Profile UUID |
| `user` | Read-only user information |
| `avatar` | Profile image |
| `first_name` | User's first name |
| `last_name` | User's last name |
| `display_name` | Display name |
| `theme` | Interface theme |
| `language` | Preferred language |
| `primary_color` | Preferred primary color |
| `timezone` | User's timezone |

The `first_name` and `last_name` fields are write-only profile inputs that update the associated User model.

The `user` field is returned as read-only user information.

Profile updates are performed transactionally. After a successful update, the associated profile cache is invalidated.

## 10. Account Deletion

**Endpoint**

    DELETE /api/v1/auth/user/delete/

This endpoint requires authentication.

The API identifies the account from the authenticated request, so no user ID is required in the request body.

The account is permanently deleted through the User model's deletion operation.

**Successful Response: HTTP 204 No Content**

No response body is returned.

## 11. Background Email Delivery

Email delivery is handled asynchronously using Celery.

The application uses two email tasks:

- `send_verification_email_code`
- `send_password_reset_email`

Both tasks use HTML and plain-text email templates.

Retry behavior:

| Setting | Value |
|---|---|
| Maximum retries | 5 |
| Retry backoff | Enabled |
| Retry jitter | Enabled |

Retryable failures include SMTP exceptions, operating-system errors, and email-delivery failures.

This keeps email delivery outside the main API request-processing flow.

## 12. Security Considerations

The authentication system includes several security mechanisms:

- Passwords are hashed using Django's password-management system.
- JWT access and refresh tokens have separate expiration periods.
- Refresh-token rotation and blacklisting are enabled.
- Logout validates refresh-token ownership.
- Password changes and resets invalidate outstanding refresh tokens.
- Email verification codes are stored as HMAC-SHA256 hashes.
- Verification codes have a limited lifetime and maximum attempt count.
- A cooldown prevents repeated verification-email requests.
- Password-reset responses do not disclose whether an account exists.
- Profile operations are restricted to the authenticated user's own profile.

---

**Related Documentation**

- [Project Architecture](architecture.md)
- [API Reference](../README.md)