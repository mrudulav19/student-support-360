# Supabase setup guide (step by step)

This guide connects Student Support 360 to your own free Supabase project. It takes about 20 minutes.
Supabase sometimes moves buttons around. If a name below doesn't match exactly, look for the closest match.

**You need:** Git, Python 3.12 or newer, and Node.js 22 or newer.
Check them in a terminal:

```bash
git --version
python3 --version      # Windows: python --version
node --version
```

---

## Step 1: Get the code

```bash
git clone https://github.com/mrudulav19/student-support-360.git
cd student-support-360
```

## Step 2: Create the Supabase project

1. Go to <https://supabase.com> and sign in (GitHub sign-in is fine).
2. Click **New project**.
3. Fill in:
   - **Name:** `student-support-360`
   - **Database password:** click *Generate a password*, then **copy it somewhere safe**, such as a password manager. You need it in Step 5 and Supabase won't show it again.
   - **Region:** the one closest to you (for India, *Mumbai*).
   - **Plan:** Free.
4. Click **Create new project** and wait 1–2 minutes until the dashboard is ready.

## Step 3: Create the database tables (run the migrations)

The `supabase/migrations/` folder holds one file per milestone. Run each one **once, oldest first**:

| File | Milestone |
| --- | --- |
| `20261218000000_initial_schema.sql` | 1: accounts, roles, courses |
| `20261220000000_academic_records.sql` | 2: student records, semesters, assignments, attendance, exams |
| `20261221000000_early_warning.sql` | 4: early warnings, history, interventions (Milestone 3 needs no migration) |

For each file:

1. In the left sidebar, open **SQL Editor**.
2. Click **New query**.
3. On your computer, open the file in any text editor, select everything and copy it.
4. Paste it into the SQL Editor and click **Run**.
5. You should see *Success. No rows returned*.
6. Check: open **Table Editor** in the sidebar. You should see `profiles`, `students`, `teachers`, `courses` and `enrollments`, each marked as having RLS enabled.

> Run the migration only once. Running it again gives "already exists" errors. That's harmless, but nothing new happens.

## Step 4: Configure sign-in

1. Sidebar → **Authentication** → **Sign In / Providers** (sometimes just **Providers**) → **Email**:
   - Make sure Email is **enabled**.
   - For development, turn **Confirm email** **off** so new accounts can sign in right away. (With it on, each new user must click an emailed link first. The free email service sends only a few emails an hour.)
   - Click **Save**.
2. Sidebar → **Authentication** → **URL Configuration**:
   - **Site URL:** `http://localhost:5173`
   - Click **Save**.

## Step 5: Collect your keys

You need four values. Write them down for Step 6.

| Value | Where to find it | Looks like |
| --- | --- | --- |
| Project URL | **Project Settings** (gear icon) → **Data API**, or the **Connect** button at the top | `https://abcdefgh.supabase.co` |
| Publishable key | **Project Settings** → **API Keys** | `sb_publishable_...` |
| Secret key | **Project Settings** → **API Keys** → *Secret keys* → reveal / create one | `sb_secret_...` |
| Database connection string | **Connect** button (top of the dashboard) → **Connection string** → **Session pooler** | `postgresql://postgres.abcdefgh:[YOUR-PASSWORD]@aws-0-....pooler.supabase.com:5432/postgres` |

- In the connection string, replace `[YOUR-PASSWORD]` (brackets included) with the database password from Step 2. If the password contains special characters such as `@`, `#` or `/`, the simplest fix is to reset the password (**Project Settings → Database → Reset database password**) to one with only letters and numbers.
- If your project only shows *Legacy API keys* (`anon` and `service_role`, both long `eyJ...` strings), use `anon` as the publishable key and `service_role` as the secret key. Also copy **Project Settings → JWT Keys → Legacy JWT secret** into `SUPABASE_JWT_SECRET` in Step 6.

> **The secret key gives full access to your database. Never put it in the frontend, never commit it, and never share it.** The publishable key is safe in the browser because the RLS rules protect the data.

## Step 6: Fill in the `.env` files

The `.env` files are git-ignored, so they never reach GitHub.

**Backend:**

```bash
cd backend
cp .env.example .env          # Windows (PowerShell): Copy-Item .env.example .env
```

Open `backend/.env` and set:

```env
SUPABASE_URL=https://abcdefgh.supabase.co
SUPABASE_JWT_SECRET=                      # leave empty unless you use legacy keys
DATABASE_URL=postgresql://postgres.abcdefgh:YourPassword@aws-0-xx.pooler.supabase.com:5432/postgres
CORS_ORIGINS=http://localhost:5173
SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
SUPABASE_SERVICE_ROLE_KEY=sb_secret_...
DEMO_PASSWORD=PickAPassword2026          # 8+ chars, letters and numbers; for the demo accounts
API_URL=http://localhost:8000
```

**Frontend:**

```bash
cd ../frontend
cp .env.example .env          # Windows (PowerShell): Copy-Item .env.example .env
```

Open `frontend/.env` and set:

```env
VITE_SUPABASE_URL=https://abcdefgh.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
VITE_API_URL=http://localhost:8000
```

## Step 7: Start the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate              # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:get_app --factory --reload --port 8000
```

Check: open <http://localhost:8000/api/health>. It should show `{"status":"ok","database":"ok"}`.
If `database` says `unavailable`, `DATABASE_URL` is wrong. Recheck the password and use the **Session pooler** string.

Leave this terminal running.

## Step 8: Add the demo data

Open a **second** terminal:

```bash
cd student-support-360/backend
source .venv/bin/activate              # Windows: .venv\Scripts\Activate.ps1
python -m scripts.seed_demo
```

This creates synthetic accounts, all with the password you set in `DEMO_PASSWORD`:

| Role | Email |
| --- | --- |
| Administrator | `ss360.admin@example.com` |
| Teacher | `ss360.t.rivera@example.com` |
| Student | `ss360.alex.morgan@example.com` |

It also creates 1 more teacher, 10 more students (some deliberately struggling: low attendance, failing marks,
missing work), 4 courses, their enrollments and a few weeks of synthetic academic records.

## Step 9: Run the completion tests

In the same second terminal:

```bash
python -m scripts.verify_milestone1
python -m scripts.verify_milestone2
python -m scripts.verify_milestone3
python -m scripts.verify_milestone4
```

Each line prints `PASS` or `FAIL`. They should end with `17/17`, `15/15`, `10/10` and `14/14 checks passed`.
If anything fails, copy the whole output and send it over.

## Step 10: Start the app and try it

Open a **third** terminal:

```bash
cd student-support-360/frontend
npm install
npm run dev
```

Open <http://localhost:5173> and try:

1. Sign in as the **student**. You see the student dashboard. Then go to `http://localhost:5173/admin` and you should get *Access denied*.
2. Sign out, then sign in as the **teacher**. You see *My courses*; click a course to see its students.
3. Sign out, then sign in as the **administrator**. You see the stats, and under *Users & roles* you can change roles.
4. Click **Create an account** and register a new user. The new account lands on the student dashboard.

## Making yourself an administrator (optional)

Sign up in the app with your own email, then in **SQL Editor** run:

```sql
update public.profiles set role = 'admin' where email = 'your-email@example.com';
```

Sign out and back in.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| Frontend shows *Configuration needed* | `frontend/.env` is missing or misnamed. Restart `npm run dev` after editing it. |
| *Cannot reach the Student Support 360 API* | The backend (Step 7) isn't running, or `VITE_API_URL` is wrong. |
| *Invalid or expired session* from the API | `SUPABASE_URL` in `backend/.env` doesn't match the frontend's, or you use legacy keys and `SUPABASE_JWT_SECRET` is empty. |
| *Email not confirmed* when signing in | Turn off **Confirm email** (Step 4), or click the link in the email. |
| Seed script: *No profile for …* | The migration (Step 3) didn't run completely. |
| *password authentication failed* | Wrong database password in `DATABASE_URL`. |
| *Missing setting: …* from a script | Add that value to `backend/.env` (the scripts read it automatically) and run the script from the `backend` folder. |
| `SUPABASE_URL` copied with `/rest/v1/` on the end | Fine: the app and scripts strip it. The value should be just `https://<project-ref>.supabase.co`. |
