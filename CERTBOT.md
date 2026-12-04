certbot certonly -d cfc-ims.cyberone.lk

or

# 1. Stop nginx so port 80 is free
sudo systemctl stop nginx

# 2. Get the cert via standalone (certbot runs its own temporary HTTP server on :80)
sudo certbot certonly --standalone -d cfc-ims.cyberone.lk

# 3. Now /etc/letsencrypt/live/cfc-ims.cyberone.lk/fullchain.pem exists,
#    so your nginx config will pass its test
sudo nginx -t

# 4. Start nginx back up
sudo systemctl start nginx
