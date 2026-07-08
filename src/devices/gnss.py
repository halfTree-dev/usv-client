"""
gnss.py
负责连接 GNSS 串口，读取并解析 GNSS 数据，将 GNSS 数据更新到全局状态字典中
"""

import multiprocessing
import multiprocessing.managers
import json
import time

import serial

from src.tools.logger import add_log


def _parse_gpgga(nmea_sentence: str) -> dict:
    # 解析 $GPGGA 语句，字段不足时返回空字典
    fields = nmea_sentence.split(",")
    if len(fields) < 10:
        return {}
    try:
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
    except (ValueError, TypeError):
        return {}


def gnss_process(command_queue : multiprocessing.Queue, logging_queue : multiprocessing.Queue,
                 global_dictionary : multiprocessing.managers.DictProxy):
    # command_queue 由 singlechip 进程消费，本进程不使用，仅保留参数以匹配调用签名
    config_path = "config/gnss.config.json"
    gnss_config = {}
    with open(config_path, "r") as f:
        gnss_config = json.load(f)
    device_path = gnss_config.get("device_path", "/dev/ttyUSB1")
    baud_rate = gnss_config.get("baud_rate", 9600)
    serial_timeout_s = gnss_config.get("serial_timeout_s", 0.2)
    retry_interval_s = gnss_config.get("retry_interval_s", 2.0)

    add_log(logging_queue, "info", "GNSS 进程启动")

    gnss_serial = None
    last_retry_time = 0.0

    while True:
        try:
            # 尝试连接 GNSS 串口
            if gnss_serial is None:
                now = time.time()
                if now - last_retry_time >= retry_interval_s:
                    last_retry_time = now
                    try:
                        gnss_serial = serial.Serial(
                            device_path,
                            baudrate=baud_rate,
                            timeout=serial_timeout_s,
                        )
                        add_log(logging_queue, "info", f"GNSS 串口已连接: {device_path}")
                    except Exception as e:
                        add_log(logging_queue, "warning", f"GNSS 串口打开失败: {e}")

            # 读取并解析 GNSS 数据
            if gnss_serial is not None and gnss_serial.in_waiting > 0:
                raw_line = gnss_serial.readline()
                gnss_message = raw_line.decode(errors="ignore").strip()
                if gnss_message:
                    global_dictionary["gnss_last_message"] = gnss_message
                    if gnss_message.startswith("$GPGGA"):
                        parsed = _parse_gpgga(gnss_message)
                        if parsed:
                            status = global_dictionary.get("usv_status", None)
                            if status is not None:
                                status.gnss_data.update(parsed)
                                status.last_update_time = int(round(time.time() * 1000))
                                global_dictionary["usv_status"] = status

        except Exception as e:
            add_log(logging_queue, "warning", "GNSS 串口错误: " + str(e))
            # 关闭并置空串口对象，供主循环重新连接
            if gnss_serial is not None:
                try:
                    gnss_serial.close()
                except Exception:
                    pass
                gnss_serial = None

        time.sleep(0.1)
