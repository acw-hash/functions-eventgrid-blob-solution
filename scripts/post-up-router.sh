#!/bin/bash

commands=("az" "azd")

for cmd in "${commands[@]}"; do
  if ! command -v "$cmd" &>/dev/null; then
    echo "Error: $cmd command is not available, check pre-requisites in README.md"
    exit 1
  fi
done

echo "Loading azd .env file from current environment..."

while IFS='=' read -r key value; do
    value=$(echo "$value" | sed 's/^"//' | sed 's/"$//')
    export "$key=$value"
done <<EOF
$(azd env get-values)
EOF

echo "Deployment mode: ${DEPLOYMENT_MODE}"

if [ "$DEPLOYMENT_MODE" = "advanced" ]; then
  echo "Routing to advanced post-deployment configuration..."
  ./scripts/post-up-advanced.sh
  if [ $? -ne 0 ]; then
    exit $?
  fi
else
  echo "Routing to simple post-deployment configuration..."
  ./scripts/post-up-simple.sh
  if [ $? -ne 0 ]; then
    exit $?
  fi
fi

echo "Post-deployment script completed successfully."
