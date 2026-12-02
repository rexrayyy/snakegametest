pipeline {
	agent any
	stages {
		stage ('Build') {
			steps {
				sh "docker build -t snakegame:${BUILD_NUMBER} ."
			}
		}
		stage ('Test') {
			steps {
				sh "docker network create net-${BUILD_NUMBER}"
				sh "docker run -d --name app-${BUILD_NUMBER} --network net-${BUILD_NUMBER} snakegame:${BUILD_NUMBER}"
				sh "docker create --name tester-${BUILD_NUMBER} --network net-${BUILD_NUMBER} -e TEST_URL=http://app-${BUILD_NUMBER}:80 -w /app python:3.11-slim sh -c 'pip install -q -r requirements.txt && pytest test.py -v'"
				sh "docker cp . tester-${BUILD_NUMBER}:/app"
				sh "docker start -a tester-${BUILD_NUMBER}"
				sh "docker rm -f app-${BUILD_NUMBER} tester-${BUILD_NUMBER} || true"
				sh "docker network rm net-${BUILD_NUMBER} || true"
				
			}
		}
		stage ('Deploy') {
			steps {
				sh "docker rm -f snakegame-prod || true"
				sh "docker run -d --name snakegame-prod --restart unless-stopped -p 8003:80 snakegame:${BUILD_NUMBER}"
			}
		}
	}
}
