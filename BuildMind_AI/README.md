# BuildMind AI — Construction Planning Workspace

A responsive Flask + SQLite starter application for early-stage construction project planning. It includes account registration/sign-in, private project records, an AI Planner, illustrative material and budget allowances, a phase timeline, project library, and downloadable PDF reports.

> **Important professional-use notice:** BuildMind AI is a planning aid, not an engineering, architectural, quantity-surveying, legal, safety, or financial service. Its built-in quantities, costs, risks and durations are illustrative only. Do not use them as construction drawings, structural specifications, a purchase order, a certified bill of quantities, or a contractor quotation. Have all project details checked by qualified professionals familiar with the site and local regulations.

## 1. What is included

- Dashboard and responsive white / light-blue / royal-blue interface
- AI Construction Planner form with project type, location, area, floors, rooms, budget and dates
- Seven selectable planning modules
- Built-in demo planning estimator (works without an API key and is clearly labelled)
- Optional live AI provider integration using a server-side API key
- Account registration, password hashing, sign-in and sign-out
- SQLite storage with per-user project ownership checks
- Save, reopen, update and delete projects
- Downloadable PDF planning report
- Material Estimator, Cost Estimator, Timeline, Security Centre, Launch Readiness, AI Assistant, Reports and Profile & Settings workspace pages

Some workspace pages are guidance panels that link to the connected project planner; they are not separate third-party services.

## 2. Requirements

- Windows 10 or 11
- Python 3.10 or newer
- VS Code (recommended)
- Internet connection for installing Python packages and optional live AI calls

## 3. Run it on Windows (beginner-friendly)

1. Extract `BuildMind_AI_Project.zip` to a folder you can find, such as `Documents\BuildMind_AI`.
2. Open VS Code.
3. Choose **File → Open Folder** and select the extracted `BuildMind_AI` folder.
4. Open **Terminal → New Terminal** in VS Code.
5. Check Python is installed:

   ```powershell
   py --version
   ```

6. Create a virtual environment:

   ```powershell
   py -m venv .venv
   ```

7. Activate it in PowerShell:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, you can use Command Prompt in VS Code and run:

   ```bat
   .venv\Scripts\activate.bat
   ```

8. Install dependencies:

   ```powershell
   py -m pip install -r requirements.txt
   ```

9. Copy `.env.example` and name the copy `.env`. In VS Code, open `.env` and replace `FLASK_SECRET_KEY` with a long random private value. You can run the project in demo mode without an AI key.
10. Start the website:

    ```powershell
    py app.py
    ```

11. Open this address in your browser: **http://127.0.0.1:5000**
12. Create an account and start a project in **AI Planner**.

Keep the terminal open while using the local website. Press `Ctrl + C` in the terminal to stop it.

## 4. Enable live AI generation (optional)

The project runs without an AI key using the built-in demo estimator. To enable live AI generation:

1. Obtain an API key directly from your chosen AI provider.
2. Put it only in your local `.env` file as `OPENAI_API_KEY=your_private_key`.
3. Check `OPENAI_BASE_URL` and `OPENAI_MODEL` match the provider account you use.
4. Stop and restart `py app.py`.

The API key is read by the Flask server and is not included in the browser JavaScript. **Never paste your private API key into ChatGPT, screenshots, source code, or a public GitHub repository.** The optional integration expects a Chat Completions-compatible endpoint. If the service is unavailable or returns an unexpected response, the app falls back to the clearly labelled demo estimator.

## 5. Project structure

```text
BuildMind_AI/
├── app.py                  # Flask routes, authentication, database, planning logic
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── .gitignore              # Excludes secrets, local database and virtual environment
├── README.md               # This setup guide
├── templates/
│   ├── base.html           # Sidebar, header and shared layout
│   ├── auth.html           # Sign-in and registration
│   ├── dashboard.html     # Main dashboard
│   ├── planner.html        # AI construction planner
│   ├── projects.html      # Saved project library
│   ├── workspace.html     # Supporting planning modules
│   └── error.html         # Error page
└── static/
    ├── style.css           # Responsive visual design
    └── app.js              # Planner generation, save and report actions
```

The SQLite database (`buildmind.db`) is created automatically the first time the app starts. Keep it private; it contains account and project data.

## 6. Security and deployment notes

This is a local development project, not a production-hosted service. Before exposing it to the public internet, have a developer complete a security review and add production-grade CSRF coverage on every form, rate limiting, secure cookie settings, HTTPS, production WSGI hosting, database backups, monitoring, and a persistent database strategy. Set a strong unique `FLASK_SECRET_KEY`, keep `FLASK_DEBUG=false`, and never deploy the development server.

## 7. Troubleshooting

- **`py` is not recognised:** install Python from the official Python website and enable the option to add Python to PATH, then reopen VS Code.
- **`No module named flask`:** activate `.venv` and run `py -m pip install -r requirements.txt` again.
- **Port 5000 is already in use:** close the other local app using that port, or set `PORT=5001` in `.env` and visit `http://127.0.0.1:5001`.
- **PowerShell activation is blocked:** use the Command Prompt activation command shown above.
- **AI result says Demo estimate:** this is expected until a valid provider API key and compatible endpoint are configured.

---
BuildMind AI — Plan smarter. Build with clarity.
