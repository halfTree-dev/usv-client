服务器向无人船发送控制命令时，发送的是一个 Json 对象
```json
{
    "action_type": "control_command",
    "client_id": "无人船的唯一标识符",
    "timestamp": "发送的时间戳",
    "command": "待处理的控制命令对象"
}
```
其中 `command` 对象的格式如下，由 `command_type` 字段和一个或多个参数字段组成，`command_type` 字段用于指明控制命令的类型，而参数字段则根据不同的 `command_type` 而有所不同。
```json
{
    "command_type": "motor_control",
    "parameters": {
        "motor1_set_speed": 0,
        "motor2_set_speed": 0
    }
}
```
目前支持的命令有
- `motor_control`：用于控制无人船的电机，参数包括 `motor1_set_speed` 和 `motor2_set_speed`，分别用于设置两个电机的目标转速。
- `camera_control`：用于控制无人船的摄像头，参数包括 `action`（取值可以是 `capture`、`record_start`、`record_stop`、`record_pause`）。

---

特别的，无人船上的摄像头对应的 Camera 进程将修改 global_dictionary 中的 `camera_state` 字段，该字段是一个对象，该对象包含以下字段
```json
{
    "image": null,
    "timestamp": 0,
    "send_flag": false,
}
```
Broadcast 进程检测 `camera_state` 字段，当 `camera_state.send_flag` 为 true 时，Broadcast 进程将 `camera_state.image` 中的图像数据发送给服务器，并将 `camera_state.send_flag` 重置为 false。

同时，Controller 进程修改 global_dictionary 中的 `camera_command` 字段来向 Camera 进程发送控制命令，该字段是一个对象，该对象包含以下字段
```json
{
    "action": [],
}
```
Camera 进程检测 `camera_command` 字段，当 `camera_command.action` 不为空时，Camera 依照列表顺序执行相应的摄像头控制命令，并将 `camera_command.action` 重置为空列表。


> 敬请期待...


- 无人船发送它的状态时，发送的是一个 Json 对象
```json
{
    "action_type": "status_update",
    "client_id": "无人船的唯一标识符",
    "timestamp": "状态更新的时间戳",
    "data": "待处理的状态数据对象"
}
```
其中 `data` 对象的格式如下
```json
{
    "motorData": {
        "started": false,
        "motor1": {
            "set_speed": 0,
            "actual_speed": 0
        },
        "motor2": {
            "set_speed": 0,
            "actual_speed": 0
        }
    },
    "gnssData": {
        // $GPGGA
        "utc_time": "",
        "latitude": "",
        "latitude_dir": "",
        "longitude": "",
        "longitude_dir": "",
        "gps_status": 0,
        "satellites": 0,
        "hdop": 0,
        "altitude": 0,
    },
    "batteryData": {
        "battery1": {
            "soc": 0
        },
        "battery2": {
            "soc": 0
        }
    }
}
```

注意：为了访问串口和 PWM 设备，进程应当以 root 权限启动