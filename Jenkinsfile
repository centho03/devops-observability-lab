// Build, test, scan and deploy one commit. Started by the post-receive hook
// on the lab Git repository (see ansible/templates/post-receive.j2).
// LAST_STAGE is recorded in each stage so a failure mail can name it.
pipeline {
    agent any
    options {
        // Two deploys at once could leave the servers on different versions.
        disableConcurrentBuilds()
    }
    // The hook passes the pushed commit, so the build uses exactly that one.
    parameters {
        string(name: 'SHA', defaultValue: '', description: 'Commit to build. Empty uses main.')
    }
    stages {
        // Fetch the commit and remember its SHA, which tags the images.
        stage('Checkout') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                checkout([
                    $class: 'GitSCM',
                    branches: [[name: params.SHA?.trim() ? params.SHA.trim() : '*/main']],
                    userRemoteConfigs: [[
                        url: 'ssh://devops@127.0.0.1/srv/git/alchemy.git',
                        credentialsId: 'lab-devops'
                    ]]
                ])
                script {
                    env.BUILD_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                }
            }
        }
        // Lint and unit tests. Node runs in a container, so cicd needs no Node install.
        stage('Quality') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                sh '''
                    set -eu
                    /opt/alchemy-tools/bin/ruff check backend
                    /opt/alchemy-tools/bin/pytest backend
                    docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/frontend":/app -w /app node:24.23.0-alpine sh -c "npm ci && npm run lint"
                '''
            }
        }
        // Each scanner runs twice: first to log HIGH and CRITICAL findings,
        // then to fail the build only on CRITICAL (see security-notes.md).
        stage('Security') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                sh '''
                    set -eu
                    /opt/alchemy-tools/bin/bandit -r backend -c bandit.yaml -lll
                    docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/frontend":/app -w /app node:24.23.0-alpine npm audit --audit-level=critical
                    trivy fs --severity HIGH,CRITICAL --exit-code 0 .
                    trivy fs --severity CRITICAL --exit-code 1 .
                    trivy image --severity HIGH,CRITICAL --exit-code 0 python:3.12.16-slim
                    trivy image --severity CRITICAL --exit-code 1 python:3.12.16-slim
                    trivy image --severity HIGH,CRITICAL --exit-code 0 node:24.23.0-alpine
                    trivy image --severity CRITICAL --exit-code 1 node:24.23.0-alpine
                '''
            }
        }
        // Images are tagged with the commit SHA, scanned, and pushed to the
        // private registry on cicd. --no-cache picks up base image fixes.
        stage('Build') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                sh '''
                    set -eu
                    docker build --pull --no-cache -t 192.168.56.15:5000/frontend:${BUILD_SHA} frontend
                    trivy image --severity HIGH,CRITICAL --exit-code 0 192.168.56.15:5000/frontend:${BUILD_SHA}
                    trivy image --severity CRITICAL --exit-code 1 192.168.56.15:5000/frontend:${BUILD_SHA}
                    docker build --pull --no-cache -t 192.168.56.15:5000/backend:${BUILD_SHA} backend
                    docker push 192.168.56.15:5000/frontend:${BUILD_SHA}
                    docker push 192.168.56.15:5000/backend:${BUILD_SHA}
                    docker image prune -f
                '''
            }
        }
        stage('Agents') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                // Runs the agent files from this commit on every machine, as devops on cicd.
                sh '''
                    set -eu
                    remote="ssh -i /var/lib/jenkins/.ssh/lab -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new devops@127.0.0.1"
                    tar -C ansible -cf - agents.yml agents-inventory.ini group_vars roles \
                      | $remote "rm -rf agents-run && mkdir -m 700 agents-run && tar -C agents-run -xf -"
                    $remote "cd agents-run && LC_ALL=C.UTF-8 ANSIBLE_CONFIG=/opt/alchemy/ansible.cfg /opt/alchemy-venv/bin/ansible-playbook -i agents-inventory.ini agents.yml -e secrets_file=/home/devops/.alchemy-secrets.yml"
                '''
            }
        }
        // Runs deploy.yml as devops. DEPLOY_STARTED tells the failure handler
        // that the servers may have changed and a rollback could be needed.
        stage('Deploy') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                script { env.DEPLOY_STARTED = 'yes' }
                sh '''
                    set -eu
                    ssh -i /var/lib/jenkins/.ssh/lab -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new devops@127.0.0.1 \
                      /opt/alchemy-venv/bin/ansible-playbook -i /opt/alchemy/inventory.ini /opt/alchemy/deploy.yml -e tag=${BUILD_SHA}
                '''
            }
        }
        // The site must serve this commit's version from both web servers.
        stage('Smoke') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                sh 'tests/smoke.sh "$BUILD_SHA"'
            }
        }
        // 30 s of traffic; fails if the 95th percentile exceeds 1 s.
        stage('Load') {
            steps {
                script { env.LAST_STAGE = env.STAGE_NAME }
                sh 'k6 run tests/load.js'
            }
        }
    }
    // Mail devops on cicd with the result.
    post {
        success {
            sh '''
                sendmail -t <<EOF
To: devops
Subject: Alchemy deployed ${BUILD_SHA}
From: jenkins@cicd
Commit: ${BUILD_SHA}
Build: ${BUILD_NUMBER}
All stages passed: Quality, Security, Build, Agents, Deploy, Smoke, Load.
URL: http://192.168.56.10/
EOF
            '''
        }
        // Roll back only when this build's deploy became the current release,
        // then mail the failed stage, the action taken and the end of the log.
        failure {
            sh '''
                set +x
                log=/var/lib/jenkins/jobs/alchemy/builds/${BUILD_NUMBER}/log
                reason=$(sed -E 's/\\x1b\\[8m[^\\x1b]*\\x1b\\[0m//g' "$log" | grep -avE '^\\[Pipeline\\]|skipped due to earlier' | tail -n 30)
                release() { python3 -c 'import json,sys; print(json.load(open("/etc/alchemy/release.json")).get(sys.argv[1],""))' "$1"; }
                previous=$(release previous || true)
                current=$(release current || true)
                if [ "${DEPLOY_STARTED:-}" = yes ] && [ "$current" = "${BUILD_SHA:-}" ] && [ -n "$previous" ]; then
                  if ssh -i /var/lib/jenkins/.ssh/lab -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new devops@127.0.0.1 \
                    /opt/alchemy-venv/bin/ansible-playbook -i /opt/alchemy/inventory.ini /opt/alchemy/rollback.yml -e tag="$previous"; then
                    action="Rolled back to ${previous}."
                  else
                    action="Rollback to ${previous} FAILED. Check the site."
                  fi
                else
                  action="No rollback was needed or possible. The live site was left as it was."
                fi
                sendmail -t <<EOF
To: devops
Subject: Alchemy build failed
From: jenkins@cicd
Commit: ${BUILD_SHA:-unknown}
Build: ${BUILD_NUMBER}
Failed stage: ${LAST_STAGE:-unknown}
Action: ${action}

Last lines of the log:
${reason}
EOF
            '''
        }
    }
}
