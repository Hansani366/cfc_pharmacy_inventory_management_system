Generate the secrets in one shot

echo "MONGO_PASSWORD=$(openssl rand -base64 32 | tr -d '=+/' | cut -c1-32)"
echo "JWT_SECRET=$(openssl rand -hex 64)"
echo "ADMIN_PASSWORD=$(openssl rand -base64 24)"
echo "PHARMACIST_PASSWORD=$(openssl rand -base64 24)"
