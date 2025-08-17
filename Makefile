.PHONY: build up down logs clean test security-scan migrate migration init-db init-db-manual reset-db generate-data monitor backup dev-setup init-oracle setup

# Build and start all services
build:
	docker-compose build

up:
	docker-compose up -d

# Start services and show logs
up-logs:
	docker-compose up

# Stop all services
down:
	docker-compose down

# Show logs for all services
logs:
	docker-compose logs -f

# Show logs for specific service
logs-api:
	docker-compose logs -f fastapi-app

logs-dash:
	docker-compose logs -f dash-app

logs-db:
	docker-compose logs -f postgres

# Clean up everything (including volumes)
clean:
	docker-compose down -v
	docker system prune -f

# Run tests
test:
	docker-compose exec fastapi-app pytest tests/ -v

# Security scans
security-scan:
	docker-compose exec fastapi-app bandit -r app/ -f json -o /app/logs/bandit-report.json
	docker-compose exec fastapi-app safety check --json --output /app/logs/safety-report.json

# Database migrations
migrate:
	docker-compose exec fastapi-app alembic upgrade head

# Generate new migration
migration:
	docker-compose exec fastapi-app alembic revision --autogenerate -m "$(MSG)"

# Initialize database with proper wait for PostgreSQL to be ready
init-db:
	@echo "Waiting for PostgreSQL to be ready..."
	@until docker-compose exec postgres pg_isready -U app_user -d monetique_app; do \
		echo "PostgreSQL is unavailable - sleeping"; \
		sleep 2; \
	done
	@echo "PostgreSQL is ready - initializing database..."
	docker cp scripts/init-app-db.sql postgres-app:/tmp/init-app-db.sql
	docker-compose exec postgres psql -U app_user -d monetique_app -f /tmp/init-app-db.sql

# Initialize Oracle simulation database with wait logic
init-oracle:
	@echo "Waiting for Oracle simulation to be ready..."
	@until docker-compose exec oracle-sim pg_isready -U oracle_user -d oracle_sim; do \
		echo "Oracle simulation is unavailable - sleeping"; \
		sleep 2; \
	done
	@echo "Oracle simulation is ready - initializing database..."
	docker cp scripts/init-oracle-simulation.sql oracle-sim:/tmp/init-oracle-simulation.sql
	docker-compose exec oracle-sim psql -U oracle_user -d oracle_sim -f /tmp/init-oracle-simulation.sql

# Alternative database initialization method
init-db-manual:
	@echo "Manual database initialization..."
	docker cp scripts/init-app-db.sql postgres-app:/tmp/init-app-db.sql
	docker-compose exec postgres psql -U app_user -d monetique_app -c "\i /tmp/init-app-db.sql"

# Database reset command for development
reset-db:
	@echo "Resetting database..."
	docker-compose exec postgres psql -U app_user -d monetique_app -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
	docker cp scripts/init-app-db.sql postgres-app:/tmp/init-app-db.sql
	docker-compose exec postgres psql -U app_user -d monetique_app -f /tmp/init-app-db.sql

# Generate test data in Oracle simulation
generate-data:
	docker-compose exec oracle-sim psql -U oracle_user -d oracle_sim -c "SELECT generate_test_data();"

# Monitor system resources
monitor:
	docker stats

# Backup databases
backup:
	mkdir -p backups
	docker-compose exec postgres pg_dump -U app_user monetique_app > backups/app_backup_$(shell date +%Y%m%d_%H%M%S).sql
	docker-compose exec oracle-sim pg_dump -U oracle_user oracle_sim > backups/oracle_backup_$(shell date +%Y%m%d_%H%M%S).sql

# Development setup
dev-setup:
	cp .env.example .env
	@echo "Please edit .env file with your configuration"
	@echo "Then run: make build && make up"

# Complete setup from scratch
setup:
	@echo "Setting up monetique monitoring system..."
	make clean
	make build
	make up
	sleep 10
	make init-db
	make init-oracle
	@echo "Setup complete! Access dashboard at http://localhost:8050"
