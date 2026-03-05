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