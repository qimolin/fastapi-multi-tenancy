# FastAPI Multi-Tenancy Template

A reusable FastAPI template with row-level multi-tenancy using a `tenant_id` column across tenant-scoped tables. Includes JWT access/refresh auth, PostgreSQL, Redis, SQLAlchemy, Alembic, and uv for package management.

> **About this template**: This is a personal starter template designed to jumpstart multi-tenant FastAPI projects. It's open for anyone to use, fork, and adapt to their specific needs. Feel free to extend it, remove what you don't need, or improve it based on your requirements.

## Features
- Row-level multi-tenancy via `tenant_id`
- JWT access + refresh tokens
- Tenant-aware dependencies and request context
- PostgreSQL + SQLAlchemy (async)
- Redis for refresh token storage
- Alembic migrations
- Docker and Docker Compose

## Quick Start

### 1) Configure environment

```bash
cp .env.example .env
```

### 2) Start all services with Docker Compose

```bash
docker-compose up -d
```

This starts PostgreSQL, Redis, and the FastAPI app. The app code is mounted as a volume for hot reload.

### 3) Run migrations

```bash
docker-compose exec -T app uv run alembic upgrade head
```

The app will be available at `http://localhost:8000`

## Tenant Model
All tenant-scoped tables include a `tenant_id` column and queries must filter by it. The template provides:
- Row-level multi-tenancy with database enforcement via PostgreSQL RLS policies
- User accounts scoped to a specific tenant
- JWT tokens containing the tenant context
- Automatic tenant isolation on all authenticated requests

## Authentication Flow

1. **User signup/creation** — Create a tenant and owner user via `POST /tenants` (the first user is automatically an admin)
2. **Login** — User provides email/password to `POST /auth/login` (no tenant ID needed)
3. **Token issuance** — System finds user's tenant and returns JWT with embedded `tenant_id`
4. **Authenticated requests** — Include `Authorization: Bearer <access_token>` header
5. **Tenant context** — Backend extracts `tenant_id` from JWT, sets RLS session variable automatically
6. **Data isolation** — PostgreSQL RLS ensures queries return only this tenant's data

## Role-Based Access Control

Users have two roles:
- **Admin** — Can manage users within the tenant (create new users, view user list)
- **Member** — Can use the application but cannot manage users

The first user created in a tenant is automatically an admin. Admins can then create new member users via:

```bash
# Get access token for logged-in admin
ACCESS_TOKEN=<token_from_login>

# Create a new user (member by default)
curl -X POST http://localhost:8000/api/v1/auth/users \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{"email":"newuser@acme.com","password":"securepass123"}'

# List all users in tenant
curl -X GET http://localhost:8000/api/v1/auth/users \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

## API Overview

### Create a tenant and owner user

```bash
curl -X POST http://localhost:8000/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{"name":"Acme","owner_email":"owner@acme.com","owner_password":"changeme123"}'
```

### Login

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=owner@acme.com&password=changeme123"
```

The response includes `access_token` and `refresh_token`. Use the access token in the `Authorization: Bearer <token>` header for subsequent requests. The token contains the tenant context, so no `X-Tenant-ID` header is required for authenticated endpoints.

### Using Role-Based Dependencies

Protect endpoints using role dependencies:

```python
from fastapi import Depends
from src.auth.dependencies import require_admin, require_role

# Admin-only endpoint
@router.post("/admin/action")
async def admin_action(current_user=Depends(require_admin)):
    """Only users with admin role can access."""
    return {"message": "Admin action completed"}

# Custom role check
@router.post("/member/action")
async def member_action(current_user=Depends(require_role("member"))):
    """Restrict to members (or higher)."""
    return {"message": "Member action completed"}

# Future: For granular permissions, extend to role-based permission checks
# async def require_permission(permission: str):
#     # Check if user has specific permission
```

## Example Domain

The template includes an **example domain** (`src/example/`) demonstrating best practices:

- **`models.py`** — Post model inheriting from `Base` and `TenantScoped`
- **`schemas.py`** — Pydantic schemas with validation (PostCreate, PostUpdate, PostResponse)
- **`service.py`** — CRUD functions with tenant-scoped queries via RLS
- **`router.py`** — Full REST API endpoints with authentication and proper HTTP status codes

The example serves as a template for creating new domains. Review the code to understand:
- How to inherit from `TenantScoped` to auto-include `tenant_id`
- How to use `get_current_user` dependency in endpoints
- How to structure CRUD operations
- How to add role-based access using `require_admin()` or `require_role()`

## Testing

Run the test suite with pytest:

```bash
docker-compose exec -T app uv run pytest tests/ -v
```

Tests include:
- **Fixtures** (`tests/conftest.py`) — Database setup, auth helpers, tenant/user creation
- **Example tests** (`tests/test_example.py`) — Complete examples of:
  - Creating/reading/updating/deleting posts
  - Authenticating requests with JWT
  - Testing tenant isolation (RLS enforcement)
  - Testing role-based access
  - Testing that unauthenticated requests fail

Use these as templates for testing your own domains.

## Creating New Domains

To add a new domain:

1. Create a new folder under `src/` (e.g., `src/products`)
2. Copy the file structure from an existing domain (or create from scratch):
   - `models.py` — Inherit from `Base` and `TenantScoped` mixin
   - `schemas.py` — Pydantic request/response models
   - `service.py` — CRUD business logic
   - `router.py` — FastAPI endpoints with `get_current_user` dependency
   - `dependencies.py` — Domain-specific dependencies (usually empty)
   - `__init__.py` — Module initialization

3. Register the router in `src/main.py`:
   ```python
   from src.products.router import router as products_router
   app.include_router(products_router, prefix=API_PREFIX)
   ```
   The `API_PREFIX` constant is defined in `src/main.py` as `/api/v1`. When upgrading to v2, you'll either create a new prefix constant for v2 routes or restructure your routers accordingly.

4. Create an Alembic migration for your new table:
   ```bash
   alembic revision --autogenerate -m "add products table"
   ```

5. Apply the migration:
   ```bash
   docker compose exec -T app uv run alembic upgrade head
   ```

## Key Patterns

- **Tenant Isolation**: Inherit from `TenantScoped` mixin to automatically add `tenant_id` column
- **RLS Policies**: Generated models work with PostgreSQL Row-Level Security
- **Authenticated Requests**: Use `get_current_user` dependency which:
  - Validates JWT token and extracts tenant_id
  - Sets PostgreSQL `app.tenant_id` session variable for RLS enforcement
  - Returns the authenticated User object
- **Role-Based Access**: Use `require_admin()` or `require_role(role_name)` dependencies to protect endpoints
- **Service Layer**: All CRUD operations properly handle tenant-scoped queries via RLS

## Extending to Full RBAC (Optional)

The template uses simple role-based access (admin/member). For more complex permission models:

1. Create a `permissions` and `roles` table
2. Use a many-to-many join table for role→permission mapping
3. Extend the User model with a relationship to roles
4. Create a `require_permission(permission_name)` dependency factory similar to `require_role()`

See comments in `src/auth/models.py` for a suggested structure.

## Notes
- Replace placeholder secrets in `.env` before production use.
- The refresh token is stored in Redis with TTL equal to its expiration.
- Row-level security is enabled for tenant-scoped tables. The app sets `app.tenant_id` per request.
