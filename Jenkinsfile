pipeline {
    agent any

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
    }

    post {
        success {
            archiveArtifacts artifacts: 'dist/**', fingerprint: true
            echo 'Pipeline finished successfully!'
        }
    }
}
