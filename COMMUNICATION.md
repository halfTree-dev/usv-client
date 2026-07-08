# MQTT 通信规定

## 服务器向无人船发送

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

## 无人船向服务器发送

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
    }
}
```

# Serial 通信规定

## 无人船向单片机发送

单片机的串口接受一系列 HEX 字符，有规律的 HEX 字符被认为是一次命令

HEX 构成的命令格式为

```
27 CC <命令类型> <数据字节长度> <数据> <数据> ... <数据> AF
```

其中 27 CC 是固定的命令头，AF 是固定的命令尾，命令类型和数据字节长度是可变的，数据字节长度是数据字节的数量，数据字节是具体的数据内容。

现在支持以下命令格式

- 命令类型 01：设置电机旋转

    数据字节长度为 8，数据字节为两个 4 字节的浮点数，分别表示电机 1 和电机 2 的转动强度

    两个浮点数的范围是 -1.0 到 1.0，其中 0.0 表示停止，1.0 表示最大速度，-1.0 表示反向最大速度。

## 单片机向无人船发送

单片机的串口回传格式与无人船向单片机发送的格式相同

HEX 构成的命令格式同样为

```
27 CC <命令类型> <数据字节长度> <数据> <数据> ... <数据> AF
```

其中 27 CC 是固定的命令头，AF 是固定的命令尾，命令类型和数据字节长度是可变的，数据字节长度是数据字节的数量，数据字节是具体的数据内容。

现在支持以下命令格式

- 命令类型 02：回传电机转速

    数据字节长度为 8，数据字节为两个 4 字节的浮点数，分别表示电机 1 和电机 2 的转速（RPM）

    两个浮点数将反映电机的实际旋转速度，单位为每分钟转数（RPM）。