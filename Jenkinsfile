pipeline {
    agent any

    triggers {
        // Executes automatically after every Git push via GitHub Webhook
        githubPush()
    }

    environment {
        APP_NAME      = 'cloudnotes-app'
        DOCKER_IMAGE  = 'kashish2301730294/cloudnotes-app'
        IMAGE_TAG     = "${env.BUILD_NUMBER}-${env.GIT_COMMIT?.take(7) ?: 'local'}"
        SONAR_PROJECT = 'cloudnotes-devops-app'
    }

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '10'))
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout SCM') {
            steps {
                checkout scm
            }
        }

        stage('Automatic Build & Dependency Install') {
            steps {
                sh '''
                    python3 -m venv .venv
                    . .venv/bin/activate
                    pip install --upgrade pip
                    pip install -r requirements.txt
                    python -m py_compile run.py app/*.py tests/*.py
                '''
            }
        }

        stage('Automatic Testing') {
            steps {
                sh '''
                    . .venv/bin/activate
                    flake8 app tests run.py --max-line-length=120
                    pytest -v --junitxml=reports/junit.xml tests/
                '''
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'reports/junit.xml'
                }
            }
        }

        stage('SonarQube Code Analysis (Security & Quality Gate)') {
            steps {
                withCredentials([string(credentialsId: 'sonarqube-token', variable: 'SONAR_TOKEN')]) {
                    sh '''
                        if command -v sonar-scanner >/dev/null 2>&1; then
                            sonar-scanner \
                              -Dsonar.projectKey=${SONAR_PROJECT} \
                              -Dsonar.host.url=${SONAR_HOST_URL:-http://sonarqube:9000} \
                              -Dsonar.login=${SONAR_TOKEN}
                        else
                            echo "sonar-scanner not installed on agent; skipping remote upload."
                        fi
                    '''
                }
            }
        }

        stage('Automatic Packaging (Docker Build & Trivy Scan)') {
            steps {
                sh '''
                    docker build -t ${DOCKER_IMAGE}:${IMAGE_TAG} -t ${DOCKER_IMAGE}:latest .
                    docker save ${DOCKER_IMAGE}:${IMAGE_TAG} -o ${APP_NAME}-${IMAGE_TAG}.tar
                    if command -v trivy >/dev/null 2>&1; then
                        trivy image --exit-code 0 --severity HIGH,CRITICAL ${DOCKER_IMAGE}:${IMAGE_TAG}
                    fi
                '''
            }
            post {
                success {
                    archiveArtifacts artifacts: "${APP_NAME}-${IMAGE_TAG}.tar", fingerprint: true
                }
            }
        }

        stage('Push Image to Registry (Secure Credentials)') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DOCKER_USER',
                    passwordVariable: 'DOCKER_PASS'
                )]) {
                    sh '''
                        echo "${DOCKER_PASS}" | docker login -u "${DOCKER_USER}" --password-stdin
                        docker push ${DOCKER_IMAGE}:${IMAGE_TAG}
                        docker push ${DOCKER_IMAGE}:latest
                    '''
                }
            }
        }

        stage('Trigger GitOps / K8s Update') {
            when {
                branch 'main'
            }
            steps {
                withCredentials([string(credentialsId: 'github-pat', variable: 'GITHUB_TOKEN')]) {
                    sh '''
                        echo "Updating Kubernetes manifest image tag to ${IMAGE_TAG} for ArgoCD sync..."
                        sed -i "s|image: .*cloudnotes-app:.*|image: ${DOCKER_IMAGE}:${IMAGE_TAG}|g" k8s/deployment.yaml
                    '''
                }
            }
        }
    }

    post {
        always {
            sh 'rm -f *.tar || true'
            cleanWs()
        }
    }
}
