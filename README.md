# Monetique Monitoring Dashboard

A comprehensive monitoring system for payment interfaces (ATM, VISA, MDS, CIS) with real-time dashboards, automated reporting, and PCI DSS compliance.

## Architecture

- **FastAPI Backend**: Authentication, API endpoints, ETL processes
- **Dash Frontend**: Interactive monitoring dashboard
- **PostgreSQL**: Application data and logs
- **Oracle Simulation**: Simulated payment system data
- **Redis**: Caching and session management
- **Docker**: Containerized deployment

## Features

- 🔐 JWT Authentication with PCI DSS compliance
- 📊 Real-time monitoring dashboard
- 📈 Historical data analysis (J-365)
- 🚨 Automated alerts and notifications
- 📧 Excel report generation and email delivery
- 🔍 ETL processes with minute-level data collection
- 🛡️ Security audit logging
- 🐳 Fully containerized deployment

## Quick Start

1. **Clone and setup**:
   \`\`\`bash
   git clone <repository>
   cd monetique-monitoring
   cp .env.example .env
   # Edit .env with your configuration
   \`\`\`

2. **Build and start services**:
   \`\`\`bash
   make build
   make up
   \`\`\`

3. **Access the applications**:
   - FastAPI Backend: http://localhost:8000
   - Dash Dashboard: http://localhost:8050
   - API Documentation: http://localhost:8000/docs

4. **Initialize with test data**:
   \`\`\`bash
   make generate-data
   \`\`\`

## Environment Configuration

### Development
\`\`\`bash
ENVIRONMENT=development
DATABASE_URL=postgresql://app_user:app_pass@localhost:5432/monetique_app
\`\`\`

### Production
\`\`\`bash
ENVIRONMENT=production
DATABASE_URL=postgresql://prod_user:secure_pass@prod-db:5432/monetique_prod
SECRET_KEY=your-production-secret-key
\`\`\`

## API Endpoints

- `POST /auth/login` - User authentication
- `GET /api/interfaces/status` - Real-time interface status
- `GET /api/kpis/realtime` - Current KPIs
- `GET /api/kpis/historical` - Historical data
- `POST /api/reports/generate` - Generate Excel reports
- `GET /api/alerts/active` - Active alerts

## Security Features

- JWT token authentication
- Password hashing with bcrypt
- Audit logging for all operations
- Rate limiting and session management
- HTTPS enforcement (production)
- Input validation and sanitization

## Monitoring

- Real-time transaction monitoring
- KPI tracking (success/failure rates)
- Performance metrics
- Alert thresholds
- Historical trend analysis

## Development

\`\`\`bash
# Run tests
make test

# Security scans
make security-scan

# View logs
make logs

# Database migrations
make migrate
\`\`\`

## Deployment

The system is designed for easy deployment across environments:

1. **Test Environment**: Use `.env` with test database
2. **Production**: Update environment variables for production settings

All configuration is externalized through environment variables for seamless deployment.
