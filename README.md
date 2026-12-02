# FreshBasket — Online Grocery Shopping System

**5th Semester DevOps Mini Project (SNPSU)** · Topic Sl. No. 17

A clean, full-stack **Online Grocery Shopping System** built with **HTML, CSS, JavaScript, Python Flask, MySQL, and Docker**, complete with **GitHub Actions CI/CD** and cloud deployment configuration (**Render / AWS**).

---

## 1. Key Features

### Customer Storefront
- Browse seeded grocery items across **Fruits, Vegetables, Dairy, Bakery, Staples, and Beverages**
- Search groceries by keyword and filter by category
- User registration and login (`Werkzeug` password hashing + anti-CSRF protection)
- Interactive **Add to Basket** (AJAX `fetch` with live cart count badge + toast feedback, plus non-JS fallback)
- Shopping Basket with quantity updates, item removal, automatic free-delivery calculation above ₹499, and checkout
- **My Orders** page showing itemized history and live delivery status (`Pending` → `Confirmed` → `Out for Delivery` → `Delivered`)

### Admin Dashboard
- Role-protected `/admin` dashboard
- Store metrics: total products, low-stock count, total orders, and gross revenue
- Add new grocery items, update prices and stock quantities, and delete products (with native `<dialog>` confirmation)
- Update customer order statuses in real time

### DevOps & Engineering Highlights
- **Containerization:** `Dockerfile` + `docker-compose.yml` running **Flask + Gunicorn** and **MySQL 8.0** with health checks and persistent volume
- **CI Pipeline:** `.github/workflows/ci.yml` runs `flake8` linting, `pytest` automated tests, and Docker image build verification on every push/PR
- **Health Endpoint:** `GET /health` returns JSON status and active DB backend for container & cloud probes
- **Deployment Ready:** `render.yaml` for Render free-tier deployment + Docker Compose instructions for AWS EC2

---

## 2. Tech Stack

| Layer | Technology |
| :--- | :--- |
| Frontend | HTML5, Modern CSS (Grid, Subgrid, `:user-invalid`), Vanilla JavaScript (`fetch`, `<dialog>`) |
| Backend | Python 3.11, Flask, Gunicorn, Werkzeug |
| Database | MySQL 8.0 (`PyMySQL`) with optional SQLite fallback for quick local tests |
| Containerization | Docker & Docker Compose |
| CI/CD | GitHub Actions (`.github/workflows/ci.yml`) |
| Deployment | Render (`render.yaml`) or AWS EC2 (Docker Compose) |

---

## 3. Project Structure

```text
├── app.py                     # Flask application routes, auth, cart, checkout, admin
├── db.py                      # MySQL/SQLite connection helper, table init, seed data
├── requirements.txt           # Python dependencies
├── Dockerfile                 # Flask + Gunicorn container image
├── docker-compose.yml         # Multi-container setup (Flask web + MySQL 8.0)
├── render.yaml                # Render deployment blueprint
├── database/
│   └── schema.sql             # MySQL schema and 12 seeded grocery products
├── static/
│   ├── css/style.css          # Responsive styling
│   ├── js/main.js             # Toast notifications, AJAX cart, validation sync
│   └── images/products/       # Local SVG product illustrations
├── templates/                 # Jinja2 HTML pages (index, login, register, cart, orders, admin)
├── tests/
│   └── test_app.py            # Automated pytest suite
└── .github/workflows/
    └── ci.yml                 # GitHub Actions CI workflow
```

---

## 4. Demo Accounts (Pre-seeded)

| Role | Email | Password |
| :--- | :--- | :--- |
| **Customer** | `student@snpsu.edu` | `Student@123` |
| **Admin** | `admin@freshbasket.com` | `Admin@123` |

---

## 5. How to Run

### Option A: Run with Docker Compose (Recommended — Flask + MySQL 8.0)
Make sure Docker Desktop is running, then run:
```bash
docker compose up --build
```
- Open the app at: `http://localhost:5000`
- Health check: `http://localhost:5000/health` (confirms `"database": "mysql"`)
- Stop containers: `docker compose down`

### Option B: Run Locally with Python (Quick Demo without MySQL setup)
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
python app.py
```
Open `http://localhost:5000` in your browser. (Without `MYSQL_HOST` set, `db.py` automatically falls back to local `grocery.db` SQLite so anyone on the team can test UI changes in seconds.)

To run locally against your own local MySQL server:
1. Copy `.env.example` to `.env` and update your MySQL credentials.
2. Load `database/schema.sql` into MySQL (or let `init_db()` create and seed the tables).
3. Run `python app.py`.

### Option C: Run Automated Tests & Linter
```bash
flake8 app.py db.py tests --max-line-length=115
pytest -v
```

---

## 6. Suggested 5-Member Team Role Split (For Git Collaboration Demo)

| Member | Ownership | Example Branch |
| :--- | :--- | :--- |
| Member 1 | Flask backend routes, session auth, checkout logic (`app.py`) | `feature/backend-routes` |
| Member 2 | MySQL schema, seed data, DB helper (`database/schema.sql`, `db.py`) | `feature/mysql-schema` |
| Member 3 | HTML templates, CSS responsive layout, product graphics (`templates/`, `static/css/`) | `feature/frontend-ui` |
| Member 4 | JavaScript interactivity, cart AJAX, admin UI & tests (`static/js/`, `tests/`) | `feature/js-and-tests` |
| Member 5 | Docker, Docker Compose, GitHub Actions CI/CD, Render/AWS deploy (`Dockerfile`, `.github/`) | `feature/devops-pipeline` |

---

## 7. Cloud Deployment Guide

### Deploy on Render (Easiest Free Tier)
1. Push this repository to GitHub.
2. In Render Dashboard, click **New + → Blueprint** and select your repo (`render.yaml` is auto-detected).
3. Render builds the app and exposes a live public HTTPS URL. *(For MySQL in production, attach a managed MySQL database such as Aiven/Railway/RDS and set `DB_BACKEND=mysql` + `MYSQL_*` env vars in Render.)*

### Deploy on AWS EC2 (Using Docker)
1. Launch an Ubuntu EC2 instance and allow inbound ports `22` (SSH) and `5000` (or `80`) in the Security Group.
2. Install Docker and Docker Compose on EC2, clone your GitHub repo, and run:
   ```bash
   docker compose up -d --build
   ```
3. Access the live application at `http://<EC2_PUBLIC_IP>:5000`.
