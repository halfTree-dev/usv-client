"""
singlechip.py
负责维护与单片机的串口通信：
1. 从 command_queue 中取出电机控制命令，按照通信协议组帧并发送给单片机
2. 读取单片机周期性回传的电机实际转速，更新到全局状态字典中
"""

import multiprocessing
import multiprocessing.managers
import json
import queue
import struct
import time

import serial

from src.middleware.processor import USVCommand
from src.tools.logger import add_log

# 串口命令帧的固定头和尾
COMMAND_HEAD = bytes([0x27, 0xCC])
COMMAND_TAIL = bytes([0xAF])

# 命令类型
COMMAND_TYPE_MOTOR_CONTROL = 0x01   # 无人船 -> 单片机：设置电机旋转
COMMAND_TYPE_MOTOR_RPM = 0x02       # 单片机 -> 无人船：回传电机转速

# 单帧的最小长度：头(2) + 命令类型(1) + 数据长度(1) + 尾(1)
MIN_FRAME_LENGTH = 5


def _build_motor_control_packet(motor1_strength: float, motor2_strength: float) -> bytes:
    # 数据为两个 4 字节小端浮点数，范围 -1.0 到 1.0
    data = struct.pack("<ff", motor1_strength, motor2_strength)
    return COMMAND_HEAD + bytes([COMMAND_TYPE_MOTOR_CONTROL, len(data)]) + data + COMMAND_TAIL


def _extract_frames(buffer: bytearray) -> list:
    # 从缓冲区中提取所有完整的命令帧，已处理的数据会从缓冲区中移除
    frames = []
    while True:
        head_idx = buffer.find(COMMAND_HEAD)
        if head_idx == -1:
            # 未找到命令头；若最后一个字节恰好是命令头首字节，则保留它以拼接下次读取
            if len(buffer) > 0 and buffer[-1] == COMMAND_HEAD[0]:
                del buffer[:-1]
            else:
                buffer.clear()
            break
        # 丢弃命令头之前的无效字节
        if head_idx > 0:
            del buffer[:head_idx]
        # 至少需要读到数据长度字段才能确定整帧长度
        if len(buffer) < 4:
            break
        data_length = buffer[3]
        frame_length = 2 + 1 + 1 + data_length + 1
        if len(buffer) < frame_length:
            break
        # 验证命令尾
        if buffer[frame_length - 1] != COMMAND_TAIL[0]:
            # 命令尾不匹配，跳过当前命令头继续向后搜索
            del buffer[:2]
            continue
        frames.append(bytes(buffer[:frame_length]))
        del buffer[:frame_length]
    return frames


def _apply_motor_rpm_frame(frame: bytes, status) -> bool:
    # 解析并应用电机转速回传帧，成功更新返回 True
    command_type = frame[2]
    data_length = frame[3]
    if command_type != COMMAND_TYPE_MOTOR_RPM or data_length != 8:
        return False
    motor1_rpm, motor2_rpm = struct.unpack("<ff", frame[4:12])
    status.motor_data["motor1"]["actual_speed"] = motor1_rpm
    status.motor_data["motor2"]["actual_speed"] = motor2_rpm
    return True


def singlechip_process(command_queue : multiprocessing.Queue, logging_queue : multiprocessing.Queue,
                       global_dictionary : multiprocessing.managers.DictProxy):
    config_path = "config/singlechip.config.json"
    singlechip_config = {}
    with open(config_path, "r") as f:
        singlechip_config = json.load(f)
    device_path = singlechip_config.get("device_path", "/dev/ttyUSB0")
    baud_rate = singlechip_config.get("baud_rate", 115200)
    serial_timeout_s = singlechip_config.get("serial_timeout_s", 0.1)
    retry_interval_s = singlechip_config.get("retry_interval_s", 2.0)

    add_log(logging_queue, "info", "单片机进程启动")

    serial_conn = None
    last_retry_time = 0.0
    read_buffer = bytearray()

    while True:
        try:
            # 尝试连接单片机串口
            if serial_conn is None:
                now = time.time()
                if now - last_retry_time >= retry_interval_s:
                    last_retry_time = now
                    try:
                        serial_conn = serial.Serial(
                            device_path,
                            baudrate=baud_rate,
                            timeout=serial_timeout_s,
                        )
                        add_log(logging_queue, "info", f"单片机串口已连接: {device_path}")
                    except Exception as e:
                        add_log(logging_queue, "warning", f"单片机串口打开失败: {e}")

            if serial_conn is not None:
                # 取出命令队列中的电机控制命令并发送给单片机
                while True:
                    try:
                        command: USVCommand = command_queue.get_nowait()
                    except queue.Empty:
                        break
                    if command.command_type != "motor_control":
                        continue
                    params = command.command_params or {}
                    motor1_speed = float(params.get("motor1_set_speed", 0))
                    motor2_speed = float(params.get("motor2_set_speed", 0))
                    packet = _build_motor_control_packet(motor1_speed, motor2_speed)
                    serial_conn.write(packet)
                    serial_conn.flush()
                    add_log(logging_queue, "info",
                            f"已向单片机发送电机控制命令: motor1={motor1_speed}, motor2={motor2_speed}")
                    # 更新全局状态中的设定转速
                    status = global_dictionary.get("usv_status", None)
                    if status is not None:
                        status.motor_data["started"] = True
                        status.motor_data["motor1"]["set_speed"] = motor1_speed
                        status.motor_data["motor2"]["set_speed"] = motor2_speed
                        status.last_update_time = int(round(time.time() * 1000))
                        global_dictionary["usv_status"] = status

                # 读取单片机回传数据并解析命令帧
                if serial_conn.in_waiting > 0:
                    read_buffer.extend(serial_conn.read(serial_conn.in_waiting))
                    frames = _extract_frames(read_buffer)
                    if frames:
                        status = global_dictionary.get("usv_status", None)
                        if status is not None:
                            updated = False
                            for frame in frames:
                                if _apply_motor_rpm_frame(frame, status):
                                    updated = True
                            if updated:
                                status.last_update_time = int(round(time.time() * 1000))
                                global_dictionary["usv_status"] = status

        except Exception as e:
            add_log(logging_queue, "warning", "单片机串口错误: " + str(e))
            # 关闭并置空串口对象，清空读缓冲，供主循环重新连接
            if serial_conn is not None:
                try:
                    serial_conn.close()
                except Exception:
                    pass
                serial_conn = None
            read_buffer.clear()

        time.sleep(0.05)
