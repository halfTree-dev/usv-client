"""
sensors.py
负责检查并读取无人船上的各类传感器数据，并将传感器数据更新到全局状态字典中
"""

import json
import multiprocessing
import multiprocessing.managers
import time

import serial

from src.middleware.status import USVStatus
from src.tools.logger import add_log

# GNSS

def _parse_gpgga(nmea_sentence: str) -> dict:
    fields = nmea_sentence.split(",")
    if len(fields) < 10:
        return {}
    return {
        "utc_time": fields[1],
        "latitude": fields[2],
        "latitude_dir": fields[3],
        "longitude": fields[4],
        "longitude_dir": fields[5],
        "gps_status": int(fields[6] or 0),
        "satellites": int(fields[7] or 0),
        "hdop": float(fields[8] or 0),
        "altitude": float(fields[9] or 0),
    }


def gnss_message_callback(message: str,
                          status: USVStatus,
                          global_dictionary: multiprocessing.managers.DictProxy,
                          logging_queue: multiprocessing.Queue):
    # 读 GNSS 并更新状态字典
    global_dictionary["gnss_last_message"] = message
    if message.startswith("$GPGGA"):
        try:
            parsed = _parse_gpgga(message)
            if parsed:
                status.gnss_data.update(parsed)
                global_dictionary["usv_status"] = status
        except Exception as e:
            add_log(logging_queue, "warning", f"GNSS GPGGA 解析失败: {e}")


def sensors_process(logging_queue : multiprocessing.Queue,
                    global_dictionary : multiprocessing.managers.DictProxy):
    config_path = "config/sensors.config.json"
    sensors_config = {}
    with open(config_path, "r") as f:
        sensors_config = json.load(f)
    gnss_device_path = sensors_config.get("gnss_device_path", "/dev/ttyUSB0")
    gnss_baud_rate = sensors_config.get("gnss_baud_rate", 9600)
    gnss_serial_timeout_s = sensors_config.get("gnss_serial_timeout_s", 0.2)

    gnss_serial = None
    last_gnss_retry_time = 0.0

    add_log(logging_queue, "info", "传感器进程启动")

    while True:
        try:
            status: USVStatus = global_dictionary.get("usv_status", None)
            if status is None:
                time.sleep(0.2)
                continue

            # 读 GNSS 串口
            if gnss_serial is None:
                now = time.time()
                if now - last_gnss_retry_time >= 2.0:
                    last_gnss_retry_time = now
                    try:
                        gnss_serial = serial.Serial(
                            gnss_device_path,
                            baudrate=gnss_baud_rate,
                            timeout=gnss_serial_timeout_s,
                        )
                        add_log(logging_queue, "info", f"GNSS 串口已连接: {gnss_device_path}")
                    except Exception as e:
                        add_log(logging_queue, "warning", f"GNSS 串口打开失败: {e}")

            if gnss_serial is not None and gnss_serial.in_waiting > 0:
                raw_line = gnss_serial.readline()
                gnss_message = raw_line.decode(errors="ignore").strip()
                if gnss_message:
                    gnss_message_callback(gnss_message, status, global_dictionary, logging_queue)

        except Exception as e:
            add_log(logging_queue, "warning", "有传感器错误发生" + str(e))
            # gnss_serial 变为 None，以供主循环串口重连
            if gnss_serial is not None:
                try:
                    gnss_serial.close()
                except Exception:
                    pass
                gnss_serial = None

        time.sleep(0.1)