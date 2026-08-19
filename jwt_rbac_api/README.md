# JWT Auth + Role-Based Access Control API

A Django REST Framework API demonstrating JWT authentication with three-tier
role-based access control (**Admin**, **Manager**, **User**) and a
Manager → User team structure.

Stack: Python 3.x, Django 4.2, Django REST Framework, djangorestframework-simplejwt, SQLite (default) / PostgreSQL (optional).

---

## 1. Setup

```bash
# 1. Clone and enter the project
git clone <your-repo-url>
cd jwt_rbac_api

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Apply migrations
python manage.py migrate

# 5a. Option A — seed a ready-made demo team (recommended for a quick look):
python manage.py seed_demo_data

# 5b. Option B — create your own Admin manually instead:
python manage.py createsuperuser
# (a `pre_save` signal automatically forces role=ADMIN on any Django superuser)

# 6. Run the server
python manage.py runserver
```

The API is now live at `http://127.0.0.1:8000/api/`.
Interactive Swagger docs: `http://127.0.0.1:8000/api/docs/`.
Django admin: `http://127.0.0.1:8000/admin/`.

### Running the tests

```bash
python manage.py test
```

35 tests cover registration rules, login, profile self-edit vs. role
self-escalation, per-role user visibility, and the full task CRUD
permission matrix (see `accounts/tests.py`, `tasks/tests.py`).

### Using PostgreSQL instead of SQLite

The project defaults to SQLite (zero config). To use PostgreSQL instead,
set these environment variables before running `migrate`/`runserver`:

```bash
export DB_ENGINE=postgres
export DB_NAME=jwt_rbac_db
export DB_USER=postgres
export DB_PASSWORD=postgres
export DB_HOST=localhost
export DB_PORT=5432
```

(and uncomment `psycopg2-binary` in `requirements.txt`).

---

## 2. Roles & Permission Logic

### Data model

`accounts.User` extends Django's `AbstractUser` with:

| Field     | Purpose                                                                 |
|-----------|--------------------------------------------------------------------------|
| `role`    | `ADMIN`, `MANAGER`, or `USER`                                            |
| `manager` | Self-referential FK to another `User` with role `MANAGER`. Only meaningful for `USER` accounts — this **is** the team structure. |

```
Admin
 └── creates → Manager        (manager field = null)
 └── creates → User            (manager field = a Manager's id)
```

A Manager's "team" is simply `User.objects.filter(manager=that_manager)`.

### Permission matrix

| Action                          | Admin        | Manager                          | User               |
|----------------------------------|--------------|-----------------------------------|---------------------|
| Register new accounts            | ✅ any role   | ❌ 403                            | ❌ 403               |
| View all users                   | ✅            | ❌ (own team + self only)         | ❌ (self only)       |
| View own team                    | ✅            | ✅                                | ❌                   |
| Edit own profile (name/email)    | ✅            | ✅                                | ✅                   |
| Edit another user's profile      | ✅            | ❌ 403/404                        | ❌ 403/404           |
| Change a user's role/manager     | ✅            | ❌ (silently ignored on own PATCH)| ❌ (silently ignored)|
| Create a task                    | ✅ any assignee | ✅ self or team member          | ✅ self only         |
| View tasks                       | ✅ all        | ✅ self + team                    | ✅ self only         |
| Update a task                    | ✅ any        | ✅ self + team                    | ✅ self only         |
| Delete a task                    | ✅            | ❌ 403                            | ❌ 403               |

This is enforced in two layers, consistently, for both `/api/users/` and
`/api/tasks/`:

1. **Queryset filtering** (`get_queryset` in each `ViewSet`) — so list/detail
   endpoints never even reveal the existence of out-of-scope objects
   (a Manager requesting another Manager's team member gets `404`, not `403`).
2. **Permission classes** (`accounts/permissions.py`, `tasks/permissions.py`)
   — object-level checks (`has_object_permission`) that gate writes/deletes,
   and view-level checks (`has_permission`) that gate actions like `create`
   and `destroy` up front.

Role/team escalation is blocked structurally: Managers and Users update
their own profile through `ProfileUpdateSerializer`, which simply doesn't
expose the `role` or `manager` fields — there's nothing to strip at
runtime, so a self-promotion attempt is a no-op rather than a bug to guard
against later.

### Signals (bonus requirement)

`accounts/signals.py` wires a `pre_save` receiver on `User`:

- Any user saved without an explicit `role` defaults to `USER`.
- Any Django superuser (e.g. from `createsuperuser`, which bypasses the
  registration serializer entirely) is force-set to `role=ADMIN`, so the
  RBAC rules stay consistent regardless of how the account was made.

A `post_save` receiver also logs every new account creation for a basic
audit trail.

---

## 3. API Reference

All endpoints except `/api/token/` and `/api/register/` (login/first admin)
require header:

```
Authorization: Bearer <access_token>
```

| Method | Endpoint                  | Access                                   | Notes |
|--------|----------------------------|-------------------------------------------|-------|
| POST   | `/api/token/`               | Public                                    | Login. Returns `access`, `refresh`, plus `role`/`user_id`/`username` |
| POST   | `/api/token/refresh/`       | Public (valid refresh token)              | Rotates the access token |
| POST   | `/api/register/`            | Admin only                                | Creates a user; `USER` role requires `manager` |
| GET    | `/api/users/`                | All roles (filtered)                      | Admin: all · Manager: self+team · User: self |
| GET    | `/api/users/{id}/`          | All roles (filtered)                      | 404 if out of scope |
| PUT/PATCH | `/api/users/{id}/`       | Self, or Admin for anyone                 | Non-admins can only edit `first_name`/`last_name`/`email` |
| POST   | `/api/tasks/`                | Admin, Manager, User                      | `assigned_to` defaults to self if omitted |
| GET    | `/api/tasks/`                | All roles (filtered)                      | Admin: all · Manager: self+team · User: self |
| GET    | `/api/tasks/{id}/`          | Owner, their Manager, or Admin            | |
| PUT/PATCH | `/api/tasks/{id}/`       | Owner, their Manager, or Admin            | |
| DELETE | `/api/tasks/{id}/`          | Admin only                                | |
| GET    | `/api/docs/`                  | Public                                    | Swagger UI |

A ready-to-import Postman collection covering every endpoint above (with
example bodies for each role) is included as `postman_collection.json`.

---

## 4. Sample Team Structure & Access Examples

Run `python manage.py seed_demo_data` to create this exact structure
(all accounts use password `DemoPass!123`):

```
admin          (ADMIN)
mgr_priya      (MANAGER)
 ├── user_ravi  (USER)  -- 2 tasks
 └── user_neha  (USER)  -- 1 task
mgr_arjun      (MANAGER)
 └── user_kabir (USER)  -- 1 task
```

### Walkthrough

```bash
BASE=http://127.0.0.1:8000/api

# 1. Log in as Admin
curl -s $BASE/token/ -X POST -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"DemoPass!123"}'
# -> {"access": "...", "refresh": "...", "role": "ADMIN", ...}

ADMIN_TOKEN="<paste access token>"

# 2. Admin registers a new Manager
curl -s $BASE/register/ -X POST \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"username":"mgr_sana","email":"sana@example.com","password":"DemoPass!123","role":"MANAGER"}'

# 3. Admin registers a User under that Manager (manager id from step 2's response)
curl -s $BASE/register/ -X POST \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"username":"user_ana","email":"ana@example.com","password":"DemoPass!123","role":"USER","manager":<mgr_sana_id>}'

# 4. Registering a USER with no manager is rejected
curl -s $BASE/register/ -X POST \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"username":"orphan","email":"o@example.com","password":"DemoPass!123","role":"USER"}'
# -> 400 {"manager": ["A User account must be assigned to a Manager."]}

# 5. Log in as mgr_priya, list users -> only self + user_ravi + user_neha come back
curl -s $BASE/token/ -X POST -H "Content-Type: application/json" \
  -d '{"username":"mgr_priya","password":"DemoPass!123"}'
MGR_TOKEN="<paste access token>"
curl -s $BASE/users/ -H "Authorization: Bearer $MGR_TOKEN"
# user_kabir (mgr_arjun's team) is NOT in the results.

# 6. mgr_priya tries to register a user -> blocked
curl -s -o /dev/null -w "%{http_code}\n" $BASE/register/ -X POST \
  -H "Authorization: Bearer $MGR_TOKEN" -H "Content-Type: application/json" \
  -d '{"username":"x","password":"DemoPass!123"}'
# -> 403

# 7. Log in as user_ravi, create a task (no assignee needed, defaults to self)
curl -s $BASE/token/ -X POST -H "Content-Type: application/json" \
  -d '{"username":"user_ravi","password":"DemoPass!123"}'
USER_TOKEN="<paste access token>"
curl -s $BASE/tasks/ -X POST -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" -d '{"title":"Write handoff notes"}'

# 8. user_ravi cannot delete it (Admin only)
curl -s -o /dev/null -w "%{http_code}\n" $BASE/tasks/<task_id>/ -X DELETE \
  -H "Authorization: Bearer $USER_TOKEN"
# -> 403

# 9. mgr_priya CAN update that task (it belongs to her team) but not delete it
curl -s -o /dev/null -w "%{http_code}\n" $BASE/tasks/<task_id>/ -X PATCH \
  -H "Authorization: Bearer $MGR_TOKEN" -H "Content-Type: application/json" \
  -d '{"status":"IN_PROGRESS"}'
# -> 200

# 10. Only Admin can delete
curl -s -o /dev/null -w "%{http_code}\n" $BASE/tasks/<task_id>/ -X DELETE \
  -H "Authorization: Bearer $ADMIN_TOKEN"
# -> 204
```

Every one of the above (plus edge cases such as cross-team access and
role self-escalation attempts) is also codified as an automated test — see
`accounts/tests.py` and `tasks/tests.py`.

---

## 5. Project Structure

```
jwt_rbac_api/
├── manage.py
├── requirements.txt
├── postman_collection.json
├── config/                  # Project settings, root URLconf
│   ├── settings.py
│   └── urls.py
├── accounts/                 # Custom User model, auth, RBAC for users
│   ├── models.py             # User (role, manager FK)
│   ├── serializers.py        # Register / User / ProfileUpdate / JWT claims
│   ├── permissions.py        # IsAdmin, IsManager, IsRegularUser, IsAdminOrManager
│   ├── signals.py            # Default-role + superuser-promotion signals
│   ├── views.py               # RegisterView, UserViewSet, CustomTokenObtainPairView
│   ├── management/commands/seed_demo_data.py
│   └── tests.py
└── tasks/                     # Sample role-protected CRUD resource
    ├── models.py              # Task (assigned_to, created_by, status)
    ├── serializers.py         # Team-boundary validation on assignment
    ├── permissions.py         # TaskAccessPermission (object-level)
    ├── views.py                # TaskViewSet
    └── tests.py
```

---

## 6. Design Notes / Trade-offs

- **Team scope = queryset, not just permissions.** Filtering happens at the
  queryset level first so out-of-scope objects 404 instead of leaking
  their existence via a 403.
- **`assigned_to` defaults to the requester** on task creation when omitted,
  so a `User` can `POST /api/tasks/` with just a `title` — reduces
  friction for the most common case while Managers/Admins can still target
  a specific team member explicitly.
- **JWT carries the `role` claim** so a frontend can branch on role without
  an extra API call, while the backend never trusts the token's role claim
  for authorization — every permission check re-reads `request.user.role`
  from the database on each request.
- **SQLite by default** per the assignment's minimum requirements; swap to
  PostgreSQL with the `DB_ENGINE=postgres` environment variables above with
  no code changes needed.
