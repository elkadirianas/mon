# Security scanning script for PCI DSS compliance
set -e

echo "🔒 Starting security scan..."

# Install security tools if not present
if ! command -v bandit &> /dev/null; then
    echo "Installing bandit..."
    pip install bandit
fi

if ! command -v safety &> /dev/null; then
    echo "Installing safety..."
    pip install safety
fi

# Python security scan
echo "🐍 Running Python security scan with bandit..."
bandit -r app/ etl/ dashboard/ alerts/ -f json -o security-reports/bandit-report.json || true
bandit -r app/ etl/ dashboard/ alerts/ -f txt

# Dependency vulnerability scan
echo "📦 Checking dependencies for vulnerabilities..."
safety check --json --output security-reports/safety-report.json || true
safety check

# Docker security scan (if available)
if command -v docker &> /dev/null; then
    echo "🐳 Running Docker security scan..."
    docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
        -v $(pwd):/src aquasec/trivy fs --security-checks vuln /src || true
fi

# Check for secrets in code
echo "🔍 Scanning for secrets..."
grep -r -i "password\|secret\|key\|token" --include="*.py" --include="*.yml" --include="*.yaml" . | \
    grep -v ".git" | grep -v "example" | grep -v "template" || echo "No secrets found in code"

# File permissions check
echo "📁 Checking file permissions..."
find . -type f -name "*.py" -perm /o+w -exec echo "World-writable file: {}" \;
find . -type f -name "*.sh" -perm /o+w -exec echo "World-writable script: {}" \;

echo "✅ Security scan completed!"
echo "📊 Reports saved in security-reports/ directory"
