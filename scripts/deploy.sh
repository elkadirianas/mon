# Production deployment script for Monetique Monitoring System
set -e

echo "🚀 Starting production deployment..."

# Check if .env.prod exists
if [ ! -f .env.prod ]; then
    echo "❌ Error: .env.prod file not found"
    echo "Please copy .env.prod.example to .env.prod and configure it"
    exit 1
fi

# Load environment variables
export $(cat .env.prod | grep -v '^#' | xargs)

# Validate required environment variables
required_vars=("POSTGRES_PASSWORD" "ORACLE_PASSWORD" "REDIS_PASSWORD" "SECRET_KEY" "JWT_SECRET_KEY")
for var in "${required_vars[@]}"; do
    if [ -z "${!var}" ]; then
        echo "❌ Error: Required environment variable $var is not set"
        exit 1
    fi
done

echo "✅ Environment variables validated"

# Create necessary directories
mkdir -p nginx/ssl
mkdir -p logs
mkdir -p backups

echo "✅ Directories created"

# Build and start services
echo "🔨 Building Docker images..."
docker-compose -f docker-compose.prod.yml build --no-cache

echo "🚀 Starting services..."
docker-compose -f docker-compose.prod.yml up -d

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 30

# Check service health
echo "🔍 Checking service health..."
docker-compose -f docker-compose.prod.yml ps

# Run database migrations
echo "🗄️ Running database migrations..."
docker-compose -f docker-compose.prod.yml exec fastapi python -c "
from app.models.base import Base, engine
Base.metadata.create_all(bind=engine)
print('Database tables created successfully')
"

# Create backup script
cat > scripts/backup.sh << 'EOF'
#!/bin/bash
# Database backup script
DATE=$(date +%Y%m%d_%H%M%S)
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U monitoring_user monetique_monitoring > backups/backup_${DATE}.sql
echo "Backup created: backups/backup_${DATE}.sql"
EOF

chmod +x scripts/backup.sh

echo "✅ Deployment completed successfully!"
echo ""
echo "🌐 Services are available at:"
echo "   - Dashboard: http://localhost:8050"
echo "   - API: http://localhost/api/"
echo "   - Health Check: http://localhost/health"
echo ""
echo "📊 To monitor logs:"
echo "   docker-compose -f docker-compose.prod.yml logs -f"
echo ""
echo "💾 To create a backup:"
echo "   ./scripts/backup.sh"
