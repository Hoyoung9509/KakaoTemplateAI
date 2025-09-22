#!/bin/bash

# Oracle Cloud Ubuntu 서버 자동 설치 스크립트
# IP: 138.2.119.75

set -e  # 에러 발생 시 스크립트 중단

# 색상 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 로깅 함수
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 시작 메시지
log_info "Oracle Cloud Ubuntu 서버 자동 설치 시작 (IP: 138.2.119.75)"
log_info "설치 항목: Docker, MySQL, Redis, ChromaDB, Node.js, Java 17, Python 3.10"

# 1. 시스템 업데이트
log_info "시스템 패키지 업데이트 중..."
sudo apt update -y
sudo apt upgrade -y

# 2. 필수 패키지 설치
log_info "필수 패키지 설치 중..."
sudo apt install -y \
    curl \
    wget \
    git \
    vim \
    htop \
    ufw \
    software-properties-common \
    apt-transport-https \
    ca-certificates \
    gnupg \
    lsb-release \
    unzip

# 3. Docker 설치
log_info "Docker 설치 중..."
if ! command -v docker &> /dev/null; then
    # Docker GPG 키 추가
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg

    # Docker 저장소 추가
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

    # Docker 설치
    sudo apt update
    sudo apt install -y docker-ce docker-ce-cli containerd.io

    # Docker 서비스 시작 및 활성화
    sudo systemctl start docker
    sudo systemctl enable docker

    # 현재 사용자를 docker 그룹에 추가
    sudo usermod -aG docker $USER

    log_success "Docker 설치 완료"
else
    log_warning "Docker가 이미 설치되어 있습니다"
fi

# 4. Docker Compose 설치
log_info "Docker Compose 설치 중..."
if ! command -v docker-compose &> /dev/null; then
    sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    sudo chmod +x /usr/local/bin/docker-compose
    log_success "Docker Compose 설치 완료"
else
    log_warning "Docker Compose가 이미 설치되어 있습니다"
fi

# 5. MySQL 설치 (호스트에서 실행)
log_info "MySQL 8.0 설치 중..."
if ! command -v mysql &> /dev/null; then
    sudo apt install -y mysql-server mysql-client

    # MySQL 필수 디렉토리 생성 및 권한 설정
    sudo mkdir -p /var/run/mysqld
    sudo chown mysql:mysql /var/run/mysqld
    sudo chmod 755 /var/run/mysqld
    sudo chown mysql:mysql /var/log/mysql

    # MySQL 서비스 시작 및 활성화
    sudo systemctl start mysql
    sudo systemctl enable mysql

    # MySQL 초기 설정 시도
    log_info "MySQL 초기 설정 중..."

    # 첫 번째 시도: 직접 접속
    if mysql -u root -e "SELECT 1;" &> /dev/null; then
        log_info "MySQL root 접속 성공 - 설정 진행"
        mysql -u root -e "
            ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY 'rootpassword';
            CREATE DATABASE IF NOT EXISTS final_project;
            CREATE USER IF NOT EXISTS 'appuser'@'%' IDENTIFIED BY 'apppassword';
            GRANT ALL PRIVILEGES ON final_project.* TO 'appuser'@'%';
            FLUSH PRIVILEGES;
        "
    # 두 번째 시도: sudo로 접속
    elif sudo mysql -u root -e "SELECT 1;" &> /dev/null; then
        log_info "MySQL sudo 접속 성공 - 설정 진행"
        sudo mysql -u root -e "
            ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY 'rootpassword';
            CREATE DATABASE IF NOT EXISTS final_project;
            CREATE USER IF NOT EXISTS 'appuser'@'%' IDENTIFIED BY 'apppassword';
            GRANT ALL PRIVILEGES ON final_project.* TO 'appuser'@'%';
            FLUSH PRIVILEGES;
        "
    else
        # 세 번째 시도: 강제 초기화 및 재설정
        log_warning "MySQL 접속 실패 - 강제 초기화 진행"

        # MySQL 완전 중지
        sudo systemctl stop mysql
        sudo pkill -f mysql || true

        # 데이터 디렉토리 초기화
        sudo rm -rf /var/lib/mysql/*
        sudo mysqld --initialize-insecure --user=mysql --datadir=/var/lib/mysql

        # MySQL 재시작
        sudo systemctl start mysql
        sleep 5

        # 설정 적용
        mysql -u root -e "
            ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY 'rootpassword';
            CREATE DATABASE IF NOT EXISTS final_project;
            CREATE USER IF NOT EXISTS 'appuser'@'%' IDENTIFIED BY 'apppassword';
            GRANT ALL PRIVILEGES ON final_project.* TO 'appuser'@'%';
            FLUSH PRIVILEGES;
        "
    fi

    # MySQL 원격 접속 허용
    sudo sed -i 's/bind-address.*/bind-address = 0.0.0.0/' /etc/mysql/mysql.conf.d/mysqld.cnf
    sudo systemctl restart mysql

    # 설정 확인
    if mysql -u root -prootpassword -e "SHOW DATABASES;" &> /dev/null; then
        log_success "MySQL 설치 및 설정 완료"
        echo "  - Root 사용자: root / rootpassword"
        echo "  - 앱 사용자: appuser / apppassword"
        echo "  - 데이터베이스: final_project"
    else
        log_error "MySQL 설정에 문제가 있습니다. 수동으로 확인해주세요."
    fi
else
    log_warning "MySQL이 이미 설치되어 있습니다"
    # 기존 설치된 MySQL의 데이터베이스 및 사용자 확인/생성
    if mysql -u root -prootpassword -e "SELECT 1;" &> /dev/null 2>&1; then
        mysql -u root -prootpassword -e "
            CREATE DATABASE IF NOT EXISTS final_project;
            CREATE USER IF NOT EXISTS 'appuser'@'%' IDENTIFIED BY 'apppassword';
            GRANT ALL PRIVILEGES ON final_project.* TO 'appuser'@'%';
            FLUSH PRIVILEGES;
        " &> /dev/null
        log_info "기존 MySQL에 프로젝트 설정 추가됨"
    fi
fi

# 6. Redis 설치 (호스트에서 실행)
log_info "Redis 설치 중..."
if ! command -v redis-server &> /dev/null; then
    sudo apt install -y redis-server

    # Redis 설정
    sudo sed -i 's/^# requirepass.*/requirepass redispassword/' /etc/redis/redis.conf
    sudo sed -i 's/bind 127.0.0.1 ::1/bind 0.0.0.0/' /etc/redis/redis.conf

    # Redis 서비스 시작 및 활성화
    sudo systemctl start redis-server
    sudo systemctl enable redis-server

    log_success "Redis 설치 및 설정 완료"
else
    log_warning "Redis가 이미 설치되어 있습니다"
fi

# 7. Node.js 18 설치
log_info "Node.js 18 설치 중..."
if ! command -v node &> /dev/null || [[ $(node -v | cut -d'v' -f2 | cut -d'.' -f1) -lt 18 ]]; then
    # NodeSource 저장소 추가
    curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
    sudo apt install -y nodejs

    log_success "Node.js $(node -v) 설치 완료"
else
    log_warning "Node.js 18 이상이 이미 설치되어 있습니다"
fi

# 8. Java 17 설치
log_info "Java 17 설치 중..."
if ! command -v java &> /dev/null || [[ $(java -version 2>&1 | head -n1 | cut -d'"' -f2 | cut -d'.' -f1) -lt 17 ]]; then
    sudo apt install -y openjdk-17-jdk openjdk-17-jre

    # JAVA_HOME 설정
    echo 'export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64' >> ~/.bashrc
    echo 'export PATH=$PATH:$JAVA_HOME/bin' >> ~/.bashrc

    log_success "Java 17 설치 완료"
else
    log_warning "Java 17 이상이 이미 설치되어 있습니다"
fi

# 9. Python 3.10 및 pip 설치
log_info "Python 3.10 설치 중..."
if ! command -v python3.10 &> /dev/null; then
    sudo add-apt-repository ppa:deadsnakes/ppa -y
    sudo apt update
    sudo apt install -y python3.10 python3.10-venv python3.10-dev python3-pip

    # python3.10을 기본 python3로 설정
    sudo update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.10 1

    log_success "Python 3.10 설치 완료"
else
    log_warning "Python 3.10이 이미 설치되어 있습니다"
fi

# 10. ChromaDB 설치 및 실행
log_info "ChromaDB 설치 중..."
if ! pgrep -f "chroma run" > /dev/null; then
    # ChromaDB 전용 디렉토리 생성
    sudo mkdir -p /opt/chromadb
    sudo chown $USER:$USER /opt/chromadb

    # ChromaDB 설치
    pip3 install chromadb

    # ChromaDB systemd 서비스 생성
    sudo tee /etc/systemd/system/chromadb.service > /dev/null <<EOF
[Unit]
Description=ChromaDB Service
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=/opt/chromadb
ExecStart=/home/$USER/.local/bin/chroma run --host 0.0.0.0 --port 8001
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

    # ChromaDB 서비스 시작 및 활성화
    sudo systemctl daemon-reload
    sudo systemctl start chromadb
    sudo systemctl enable chromadb

    log_success "ChromaDB 설치 및 서비스 설정 완료"
else
    log_warning "ChromaDB가 이미 실행 중입니다"
fi

# 11. 방화벽 설정
log_info "방화벽 설정 중..."
sudo ufw --force enable
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw allow 3306/tcp  # MySQL
sudo ufw allow 6379/tcp  # Redis
sudo ufw allow 8001/tcp  # ChromaDB
sudo ufw allow 8000/tcp  # AI Service (개발용)
sudo ufw allow 8080/tcp  # Backend (개발용)
sudo ufw allow 3000/tcp  # Frontend (개발용)

log_success "방화벽 설정 완료"

# 12. 프로젝트 디렉토리 생성
log_info "프로젝트 디렉토리 준비 중..."
PROJECT_DIR="/home/$USER/final_6team_pls_jober"
if [ ! -d "$PROJECT_DIR" ]; then
    mkdir -p "$PROJECT_DIR"
    log_info "프로젝트 디렉토리 생성: $PROJECT_DIR"
else
    log_warning "프로젝트 디렉토리가 이미 존재합니다: $PROJECT_DIR"
fi

# 13. 환경변수 파일 템플릿 생성
log_info "환경변수 파일 템플릿 생성 중..."
cat > "$PROJECT_DIR/.env.template" <<EOF
# Database Configuration
DB_HOST=138.2.119.75
DB_PORT=3306
DB_NAME=final_project
DB_USERNAME=appuser
DB_PASSWORD=apppassword

# Redis Configuration
REDIS_HOST=138.2.119.75
REDIS_PORT=6379
REDIS_PASSWORD=redispassword

# ChromaDB Configuration
CHROMADB_HOST=138.2.119.75
CHROMADB_PORT=8001

# JWT Configuration
JWT_SECRET=your-jwt-secret-key-here

# OpenAI Configuration
OPENAI_API_KEY=your-openai-api-key-here

# Kakao OAuth2 Configuration
KAKAO_CLIENT_ID=your-kakao-client-id-here
KAKAO_CLIENT_SECRET=your-kakao-client-secret-here
KAKAO_REDIRECT_URI=http://138.2.119.75/auth/kakao/callback

# AI Service Configuration
AI_SERVICE_URL=http://138.2.119.75:8000
BACKEND_SERVICE_URL=http://138.2.119.75:8080

# Server Configuration
SERVER_IP=138.2.119.75
EOF

log_success "환경변수 파일 템플릿 생성 완료: $PROJECT_DIR/.env.template"

# 14. 서비스 상태 확인
log_info "설치된 서비스 상태 확인 중..."
echo "=== 서비스 상태 ==="
systemctl is-active docker && echo "✅ Docker: 실행 중" || echo "❌ Docker: 중지됨"
systemctl is-active mysql && echo "✅ MySQL: 실행 중" || echo "❌ MySQL: 중지됨"
systemctl is-active redis-server && echo "✅ Redis: 실행 중" || echo "❌ Redis: 중지됨"
systemctl is-active chromadb && echo "✅ ChromaDB: 실행 중" || echo "❌ ChromaDB: 중지됨"

echo ""
echo "=== 버전 정보 ==="
docker --version
docker-compose --version
mysql --version
redis-server --version
node --version
npm --version
java -version 2>&1 | head -n1
python3 --version

# 15. 최종 안내 메시지
log_success "Oracle Cloud 서버 설정이 완료되었습니다!"
echo ""
echo "=========================================="
echo "🎉 설치 완료 안내"
echo "=========================================="
echo ""
echo "📍 서버 정보:"
echo "  - IP 주소: 138.2.119.75"
echo "  - 프로젝트 디렉토리: $PROJECT_DIR"
echo ""
echo "🔧 설치된 서비스:"
echo "  - Docker & Docker Compose"
echo "  - MySQL 8.0 (포트: 3306)"
echo "  - Redis (포트: 6379)"
echo "  - ChromaDB (포트: 8001)"
echo "  - Node.js 18"
echo "  - Java 17"
echo "  - Python 3.10"
echo ""
echo "🔑 데이터베이스 정보:"
echo "  - MySQL 관리자: root / rootpassword (로컬 접속만)"
echo "  - MySQL 앱용: appuser / apppassword (외부 접속 가능)"
echo "  - 데이터베이스명: final_project"
echo "  - Redis 비밀번호: redispassword"
echo ""
echo "📋 다음 단계:"
echo "  1. 프로젝트 코드를 $PROJECT_DIR에 클론하세요"
echo "  2. .env.template을 .env로 복사하고 API 키들을 설정하세요"
echo "  3. deploy.sh 스크립트를 실행하여 애플리케이션을 배포하세요"
echo ""
echo "🌐 서비스 접속 URL (배포 후):"
echo "  - 프론트엔드: http://138.2.119.75"
echo "  - 백엔드 API: http://138.2.119.75/api"
echo "  - AI 서비스: http://138.2.119.75/ai"
echo "  - ChromaDB: http://138.2.119.75:8001"
echo ""
echo "⚠️ 주의사항:"
echo "  - 새 터미널 세션에서 Docker 명령어를 사용하려면 재로그인하세요"
echo "  - 환경변수 파일에 실제 API 키들을 설정해야 합니다"
echo "  - 방화벽이 활성화되어 있으니 필요한 포트만 열어두세요"
echo ""
echo "🔧 MySQL 연결 테스트:"
echo "  - 로컬: mysql -u root -prootpassword"
echo "  - 외부: mysql -h 138.2.119.75 -u appuser -papppassword final_project"
echo "  - 앱용: mysql -u appuser -papppassword final_project"
echo ""
echo "=========================================="

log_success "설치 스크립트 실행 완료!"