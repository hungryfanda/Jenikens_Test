pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timeout(time: 10, unit: 'MINUTES')
    }

    parameters {
        string(
            name: 'DEPLOY_DIR',
            defaultValue: '/var/www/html/india-auto-insights',
            description: 'Local web server directory to deploy static files into (e.g., nginx or Apache web root).'
        )
        string(
            name: 'SMOKE_TEST_PORT',
            defaultValue: '18080',
            description: 'Localhost port used temporarily for the python3 -m http.server smoke test.'
        )
        booleanParam(
            name: 'SKIP_DEPLOY',
            defaultValue: false,
            description: 'Run checkout and smoke test without copying files to DEPLOY_DIR.'
        )
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Smoke Test') {
            steps {
                sh '''
                    set -eu

                    command -v python3 >/dev/null 2>&1 || {
                        echo "ERROR: python3 is required for the smoke test." >&2
                        exit 1
                    }

                    PID_FILE=".smoke_server.pid"
                    LOG_FILE=".smoke_server.log"
                    PORT="$SMOKE_TEST_PORT"

                    cleanup() {
                        if [ -f "$PID_FILE" ]; then
                            SERVER_PID="$(cat "$PID_FILE")"
                            if kill -0 "$SERVER_PID" 2>/dev/null; then
                                kill "$SERVER_PID" 2>/dev/null || true
                                wait "$SERVER_PID" 2>/dev/null || true
                            fi
                            rm -f "$PID_FILE"
                        fi
                    }
                    trap cleanup EXIT

                    python3 -m http.server "$PORT" --bind 127.0.0.1 >"$LOG_FILE" 2>&1 &
                    echo $! > "$PID_FILE"

                    python3 - "$PORT" <<'PYEOF'
import sys
import time
import urllib.request

port = sys.argv[1]
base_url = f"http://127.0.0.1:{port}"
checks = [
    ("test_bs5.html", 'src="users.js"'),
    ("users.js", "window.ALLOWED_USERS"),
    ("README.md", "India Auto Insights"),
]

# Wait briefly for the HTTP server to start accepting connections.
last_err = None
for _ in range(20):
    try:
        with urllib.request.urlopen(f"{base_url}/test_bs5.html", timeout=2) as resp:
            if resp.status == 200:
                break
    except Exception as exc:
        last_err = exc
        time.sleep(0.2)
else:
    raise RuntimeError(f"Smoke test server did not become ready on {base_url}: {last_err}")

for path, marker in checks:
    url = f"{base_url}/{path}"
    with urllib.request.urlopen(url, timeout=5) as resp:
        body = resp.read().decode("utf-8")
        assert resp.status == 200, f"Unexpected status {resp.status} for {url}"
        assert len(body) > 0, f"Empty response for {url}"
        assert marker in body, f"Missing expected marker {marker!r} in {path}"
        print(f"OK {resp.status} {url} ({len(body)} bytes)")

print("Smoke test passed.")
PYEOF
                '''
            }
        }

        stage('Deploy') {
            when {
                expression { return !params.SKIP_DEPLOY }
            }
            steps {
                sh '''
                    set -eu

                    TARGET="$DEPLOY_DIR"
                    echo "Deploying static site to: $TARGET"

                    if ! mkdir -p "$TARGET" 2>/dev/null; then
                        echo "ERROR: Cannot create $TARGET. Ensure the Jenkins user has write permissions." >&2
                        exit 1
                    fi

                    if [ ! -w "$TARGET" ]; then
                        echo "ERROR: $TARGET is not writable by $(id -un)." >&2
                        exit 1
                    fi

                    for file in test_bs5.html users.js README.md; do
                        [ -f "$file" ] || {
                            echo "ERROR: Missing required file: $file" >&2
                            exit 1
                        }
                        cp -f "$file" "$TARGET/$file"
                        chmod 644 "$TARGET/$file"
                    done

                    # Verify deployed files exist and are non-empty.
                    for file in test_bs5.html users.js README.md; do
                        [ -s "$TARGET/$file" ] || {
                            echo "ERROR: Deployed file missing or empty: $TARGET/$file" >&2
                            exit 1
                        }
                    done

                    echo "Deployment complete: $TARGET"
                    ls -la "$TARGET"
                '''
            }
        }
    }

    post {
        always {
            sh '''
                if [ -f .smoke_server.pid ]; then
                    SERVER_PID="$(cat .smoke_server.pid)"
                    kill "$SERVER_PID" 2>/dev/null || true
                    rm -f .smoke_server.pid
                fi
                rm -f .smoke_server.log
            '''
        }
        success {
            echo "Pipeline succeeded."
        }
        failure {
            echo "Pipeline failed. Check the stage logs above for details."
        }
    }
}
