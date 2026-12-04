proxy_http_version 1.1;
proxy_set_header Connection "";
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
# Chỉ gửi địa chỉ của kết nối tới Nginx: nối thêm header do client gửi lên sẽ cho phép giả IP để vượt giới hạn.
# Có proxy phía trước (Caddy, Cloudflare) thì khai set_real_ip_from trong default.conf, $remote_addr sẽ là IP thật.
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $forwarded_proto;
proxy_read_timeout 60s;
