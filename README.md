# Relay | React + FastAPI + MongoDB

A local learning project for the signup and sign-in lessons. The inbox is an empty signed-in screen. Sending messages, email recovery and MFA are outside this example.

## Option A — Docker Desktop

Start Docker Desktop with Linux containers. Extract the ZIP, open the message-app folder in a terminal and run

```sh
docker compose up --build
```

Open http://localhost:8000 and choose **New to Relay? Create an account**. API documentation is at http://localhost:8000/docs. Stop with Ctrl+C and then `docker compose down`. The accounts volume keeps data between runs. MongoDB is internal to Compose. No host MongoDB installation is needed.

## Option B — Windows PowerShell development

Use Python 3.12 or 3.13, Node.js 24 with npm and a running local MongoDB server on port 27017. MongoDB Compass alone is a database viewer. Skip Docker Compose for this option.

Open two terminals in the extracted message-app folder. In terminal 1 run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In terminal 2 run

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173 or the URL printed by Vite. Vite forwards /api requests to FastAPI on port 8000. If startup times out, check MongoDB is running. To change the database, set MONGO_URI and MONGO_DB in terminal 1 before starting Python. Defaults are mongodb://127.0.0.1:27017 and message_app. The app reads environment variables directly.

## Try the workflow

1. Create Kumar Makala, Bangalore, India with username kmakala and a new practice passphrase of 15–128 characters. Never reuse a real password.
2. Sign in with an incorrect password. Expect “Invalid username or password.”
3. Sign in correctly. Refresh the inbox. The session should persist.
4. Sign out, then refresh. The sign-in page should appear.
5. Try creating kmakala again. The availability check should show that it is taken.

## Follow the code

- frontend/src/main.jsx contains the form, 300 ms username check, API calls and session restoration. frontend/src/style.css controls layout.
- backend/main.py contains the Pydantic models, FastAPI routes and PyMongo calls. FastAPI converts JSON to validated Python objects.
- MongoDB users holds account details and an Argon2id password hash. The unique username index handles simultaneous registrations. sessions holds hashed random session IDs, user IDs and expiry times. attempts counts requests in one-minute windows.
- To inspect local data with Compass under option B, connect to mongodb://127.0.0.1:27017 and open message_app. Avoid sharing screenshots of private account data.

| Request | Purpose |
| --- | --- |
| GET /api/available?username=kmakala | Check availability |
| POST /api/signup | Create a user with name, city, country, username and password |
| POST /api/signin | Verify username and password, set an HttpOnly cookie |
| GET /api/me | Return the signed-in name and username or HTTP 401 |
| POST /api/logout | Revoke the session and clear the cookie |

For direct API clients include the header `X-App: chat` on every POST and keep cookies between requests. The built-in docs display schemas. Use React or a client that can supply the custom header for POST requests.

## Local development settings

Sessions expire after eight hours. The API checks expiry on each protected request even before MongoDB removes expired records. Sign-in allows 12 attempts per minute per client IP. The development proxy may share a single IP between browsers. The public signup availability feature reveals registered usernames by design.

This local example uses HTTP and a private Docker network with no MongoDB password. Before hosting, configure HTTPS and COOKIE_SECURE=true, database authentication and network isolation, trusted proxy settings, appropriate rate limits and a security review. Keep the UI and API on one origin. Do not commit secrets.
