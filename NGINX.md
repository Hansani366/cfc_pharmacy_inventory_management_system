cd /etc/nginx/sites-available/

nano cfc-ims.cyberone.lk

copy and paste the content from Nginx.conf

sudo ln -s /etc/nginx/sites-available/cfc-ims.cyberone.lk \
           /etc/nginx/sites-enabled/cfc-ims.cyberone.lk
