# India Auto Insights

A responsive **Bootstrap 5.3.8** web app featuring a sign-in gate and an interactive dashboard displaying the **Top 10 Best-Selling Cars in India (CY 2025)**.

## Features

- **Shared Responsive Header**: Sticky navbar with logo and website title across both the sign-in and dashboard views (showing the signed-in username and **Sign out** button after login).
- **Clean Sign-In Screen**: Centered login card with left-aligned `username` / `password` inputs, greyed placeholders, password visibility toggle, inline validation, and **Remember me** persistence (`localStorage` vs. `sessionStorage`).
- **Hashed Credential Storage**: Passwords are stored in `users.js` as salted **PBKDF2-HMAC-SHA256** hashes (100,000 iterations, unique 16-byte random salt per user) and verified via the browser's Web Crypto API (`crypto.subtle`) with constant-time comparison.
- **Interactive Car Sales Table**:
  - Static CY 2025 domestic wholesale figures (units) with Indian number formatting (`en-IN`).
  - Clickable / keyboard-accessible sortable headers (`aria-sort` + sort arrow indicators).
  - Per-column search inputs inside the table header plus a global search bar and **Clear filters** button.
  - Dynamic KPI summary cards and table footer totaling displayed units.
  - Fully responsive layout (2×2 KPI cards on mobile, collapsible navbar, horizontal-scroll `.table-responsive` table with swipe hint below `992px`).

## Project Structure

| File | Purpose |
| :--- | :--- |
| `test_bs5.html` | Single-page UI, Bootstrap 5 layout, Web Crypto verification, search/sort table logic, and static CY 2025 dataset. |
| `users.js` | Authorized usernames mapped to salted PBKDF2-HMAC-SHA256 password hashes (`window.ALLOWED_USERS`). |
| `Jenkinsfile` | Declarative Jenkins pipeline for smoke testing and deploying to a local web server directory. |
| `README.md` | Project overview, usage instructions, and password hashing guide. |

## How to Run

### Option 1: Local HTTP Server (Recommended)

Serving over `http://localhost` guarantees full **Web Crypto API** support in all browsers:

```bash
python3 -m http.server 8000
```

Then open [http://localhost:8000/test_bs5.html](http://localhost:8000/test_bs5.html) in your browser.

### Option 2: Direct File Open

You can also open `test_bs5.html` directly in a Chromium-based browser (`file://`). Keep `users.js` in the same folder.

## Authorized Demo Accounts

The following demo usernames are preconfigured in `users.js` (plaintext passwords are not stored in the repository):

- `test1`
- `test2`
- `test3`

### Adding or Updating a User

Generate a new salted PBKDF2-HMAC-SHA256 entry with Python 3:

```bash
python3 -c "
import getpass, hashlib, json, secrets
user = input('Username: ').strip()
pw = getpass.getpass('Password: ')
salt = secrets.token_hex(16)
iterations = 100000
digest = hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), bytes.fromhex(salt), iterations).hex()
print(json.dumps({user: {'salt': salt, 'iterations': iterations, 'hash': digest}}, indent=2))
"
```

Paste the generated entry into `window.ALLOWED_USERS` inside `users.js`.

## Jenkins Pipeline

The included [Jenkinsfile](Jenkinsfile) defines a declarative pipeline with three stages:

1. **Checkout**: Pulls the repository (`checkout scm`).
2. **Smoke Test**: Temporarily serves the workspace on `127.0.0.1` using `python3 -m http.server`, verifies HTTP `200` and key content markers for `test_bs5.html`, `users.js`, and `README.md`, and always stops the temporary server.
3. **Deploy**: Copies `test_bs5.html`, `users.js`, and `README.md` into `DEPLOY_DIR` with `644` permissions and verifies the deployed files are non-empty.

### Parameters

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `DEPLOY_DIR` | `/var/www/html/india-auto-insights` | Target local web server folder (nginx / Apache). |
| `SMOKE_TEST_PORT` | `18080` | Temporary localhost port for the smoke test server. |
| `SKIP_DEPLOY` | `false` | Run checkout and smoke test without copying files. |

### One-Time Server Setup

Ensure the `jenkins` user can write to the target directory:

```bash
sudo mkdir -p /var/www/html/india-auto-insights
sudo chown -R jenkins:www-data /var/www/html/india-auto-insights
sudo chmod 755 /var/www/html/india-auto-insights
```

*(Note: When running on a non-localhost HTTP URL, browsers restrict `crypto.subtle`. Serve the deployed site over **HTTPS** so Web Crypto password verification works.)*

## Security Note

Because this is a static, client-side application with no backend server, PBKDF2-HMAC-SHA256 hashing prevents plaintext passwords from sitting in `users.js`, **but it is not suitable for production security**. A determined user can still inspect the hashes offline or bypass client-side UI gating via browser DevTools. For real deployments, move authentication and session handling to a backend server over HTTPS using `bcrypt`, `scrypt`, or `Argon2`.

## Data Source

Car sales figures represent static Calendar Year (CY) 2025 Indian domestic wholesale estimates compiled from automotive industry reports (e.g., Auto Punditz, GaadiWaadi). Ex-showroom price ranges are approximate values in ₹ Lakh.
