# Parcel Tracking — Telegram Mini App

React/Vite frontend + Django REST Framework + PostgreSQL + python-telegram-bot.
All user-facing text is Uzbek. Admin and courier operations are performed in Telegram;
the Mini App is available only to regular users.

## 1) Local Windows setup

Requirements: Python 3.11+, Node.js 20+, PostgreSQL 15+.

1. Create a PostgreSQL database named `parcel_tracking` and a database user/password.
2. Copy `backend/.env.example` to `backend/.env` and fill in values.
3. Open CMD in `backend`:
   ```bat
   py -3.11 -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```
4. In another CMD, open `frontend`:
   ```bat
   npm install
   copy .env.example .env
   npm run dev
   ```
5. For Telegram testing, the Mini App must use an HTTPS URL. Deploy the frontend first,
   set `WEBAPP_URL`, then run the bot in another terminal:
   ```bat
   cd backend
   .venv\Scripts\activate
   python -m bot.main
   ```

## 2) Telegram setup

- Create a bot with @BotFather and set `BOT_TOKEN`.
- Set `BOT_USERNAME` and `WEBAPP_URL` in backend environment.
- Add your Telegram numeric ID to `ADMIN_IDS` (comma-separated).
- Set `ADMIN_GROUP_ID` and `COURIER_GROUP_ID` to the relevant group IDs.
- Add the bot to both groups and grant permission to send messages.
- Start the bot and send `/start` to it.
- Create courier users in Django admin (`/admin/`) with their Telegram ID and active flag.
- Admin group buttons assign couriers; courier group buttons update assigned parcels.
- `initData` authentication is mandatory. Do not use the Mini App via a plain browser
  unless you implement a separate development-only authentication method.

## 3) Render deployment

Create a PostgreSQL database on Render. Create a Web Service from this repository:
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn config.wsgi:application`
- Add environment variables from `.env.example`; set `DEBUG=False`, `ALLOWED_HOSTS`,
  `DATABASE_URL` to Render's internal database URL, and `WEBAPP_URL` to Netlify URL.
- Run `python manage.py migrate` as a one-off shell command after deploy.
- Create a Background Worker from the same repository:
  - Root Directory: `backend`
  - Build Command: `pip install -r requirements.txt`
  - Start Command: `python -m bot.main`
  - Use the same environment variables.
- Use persistent PostgreSQL; do not rely on SQLite in production.

## 4) Netlify deployment

- Base directory: `frontend`
- Build command: `npm run build`
- Publish directory: `dist`
- Set `VITE_API_URL` to the Render backend URL (for example `https://your-api.onrender.com/api`).
- Deploy, then copy the Netlify HTTPS URL into backend `WEBAPP_URL`.
- Configure Telegram Mini App URL in BotFather if desired.

## 5) Important operational notes

- Admin/courier Telegram IDs and group IDs are numeric.
- The first time a user opens the app, Telegram sends `initData`; backend validates its
  HMAC signature and freshness.
- A tracking lookup request is rate-limited/deduplicated for the same user/code.
  A request for a code that does not exist is recorded and sent to the admin group.
- A parcel becomes visible to a user only when its Telegram ID is attached to that parcel.
  Admins can associate the requesting user with a parcel from Django admin or extend the
  workflow to approve a request in the admin group.
- Never commit `.env`, bot tokens, or database credentials.
