# 守护进程设置

为了让该进程能够自行启动，设置 usv-client 为守护进程

- /etc/usv-client/mqtt.env 包含密码
```ini
MQTT_PASS=<密码>
```

- 服务单元位于 /etc/systemd/system/usv-client.service
```ini
[Unit]
Description=USV Client
After=network-online.target
Wants=network-online.target

[Service]
Type=simple

User=root
Group=root

WorkingDirectory=/home/usv/usv-client

ExecStart=/home/usv/usv-client/.venv/bin/python /home/usv/usv-client/main.py

EnvironmentFile=/etc/usv-client/mqtt.env

Restart=on-failure
RestartSec=5
TimeoutStopSec=15

KillSignal=SIGINT
FinalKillSignal=SIGTERM

StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

执行

```sh
sudo systemctl daemon-reload
sudo systemctl enable usv-client.service
```