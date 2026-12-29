pipeline {
    agent any

    environment {
        APP_NAME     = 'Automobile Insights'
        APP_PORT     = '8000'
        APP_DIR      = '/tmp/automobile-insights'
        APP_PID_FILE = '/tmp/automobile-insights.pid'
        APP_LOG_FILE = '/tmp/automobile-insights.log'
    }

    stages {
        stage('Verify Files') {
            steps {
                sh 'ls -la'
                sh 'test -f test_bs5.html'
                sh 'test -f users.js'
            }
        }

        stage('Build') {
            steps {
                sh 'rm -rf dist && mkdir -p dist'
                sh 'cp test_bs5.html users.js dist/'
            }
        }

        stage('Smoke Check') {
            steps {
                sh '''
                    set -eu
                    python3 -m http.server 18080 --bind 127.0.0.1 --directory dist >/dev/null 2>&1 &
                    SERVER_PID=$!
                    trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT

                    python3 - <<'PYEOF'
import time, urllib.request

base = "http://127.0.0.1:18080"
for _ in range(20):
    try:
        with urllib.request.urlopen(f"{base}/test_bs5.html", timeout=2) as r:
            if r.status == 200:
                break
    except Exception:
        time.sleep(0.2)

for path, marker in [
    ("test_bs5.html", 'src="users.js"'),
    ("users.js", "window.ALLOWED_USERS"),
]:
    with urllib.request.urlopen(f"{base}/{path}", timeout=5) as r:
        body = r.read().decode("utf-8")
        assert r.status == 200, f"{path}: HTTP {r.status}"
        assert marker in body, f"{path}: missing {marker!r}"
        print(f"OK {r.status} {base}/{path} ({len(body)} bytes)")
PYEOF
                '''
            }
        }

        stage('Start Web Server') {
            steps {
                withEnv(['JENKINS_NODE_COOKIE=dontKillMe']) {
                    sh '''
                        set -eu

                        # Deploy built files into a stable runtime directory so future rebuilds don't break the running app.
                        rm -rf "$APP_DIR" && mkdir -p "$APP_DIR"
                        cp dist/test_bs5.html dist/users.js "$APP_DIR/"
                        cp dist/test_bs5.html "$APP_DIR/index.html"

                        # Stop any previously started server instance tracked by the PID file.
                        if [ -f "$APP_PID_FILE" ]; then
                            OLD_PID="$(cat "$APP_PID_FILE")"
                            if kill -0 "$OLD_PID" 2>/dev/null; then
                                echo "Stopping previous $APP_NAME server (PID $OLD_PID)..."
                                kill "$OLD_PID" 2>/dev/null || true
                                for _ in 1 2 3 4 5; do
                                    kill -0 "$OLD_PID" 2>/dev/null || break
                                    sleep 0.2
                                done
                            fi
                            rm -f "$APP_PID_FILE"
                        fi

                        # Keep the server alive after the Jenkins build ends.
                        nohup python3 -m http.server "$APP_PORT" --bind 127.0.0.1 --directory "$APP_DIR" \
                            </dev/null >"$APP_LOG_FILE" 2>&1 &
                        NEW_PID=$!
                        echo "$NEW_PID" > "$APP_PID_FILE"

                        # Wait until the server responds with HTTP 200 on all app files.
                        if ! python3 - <<'PYEOF'
import os, sys, time, urllib.request

port = os.environ["APP_PORT"]
base = f"http://127.0.0.1:{port}"
last_err = None

for _ in range(25):
    try:
        with urllib.request.urlopen(f"{base}/test_bs5.html", timeout=2) as r:
            if r.status == 200:
                break
    except Exception as exc:
        last_err = exc
        time.sleep(0.2)
else:
    print(f"ERROR: Server did not start on {base}: {last_err}", file=sys.stderr)
    sys.exit(1)

for path in ("index.html", "test_bs5.html", "users.js"):
    with urllib.request.urlopen(f"{base}/{path}", timeout=5) as r:
        assert r.status == 200, f"{path}: HTTP {r.status}"
        print(f"READY {r.status} {base}/{path}")
PYEOF
                        then
                            echo "--- Server log ---" >&2
                            cat "$APP_LOG_FILE" >&2 || true
                            exit 1
                        fi

                        echo "$APP_NAME is running (PID $NEW_PID): http://localhost:$APP_PORT/"
                        echo "Logs: $APP_LOG_FILE | PID file: $APP_PID_FILE"
                    '''
                }
            }
        }
    }

    post {
        success {
            archiveArtifacts artifacts: 'dist/**', fingerprint: true
            echo 'Pipeline finished successfully!'
        }
    }
}
