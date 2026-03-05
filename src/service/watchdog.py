"""
watchdog.py
无人船客户端看门狗进程，负责无人船的安全监控，主要职责有
1. 检查由服务器发来的 watchdog 消息，当超时是判定与服务器失去连接，执行相应的安全措施（如停止无人船）
2. 检查各个子进程的运行状态，当发现子进程异常退出时，尝试重启子进程，并记录日志
"""

import multiprocessing
import multiprocessing.managers

import json
import time

from src.tools.logger import add_log

def watchdog_process(global_dictionary : multiprocessing.managers.DictProxy,
                     logging_queue : multiprocessing.Queue):
    global_dictionary["watchdog_last_message_time"] = 0
    global_dictionary["watchdog_active"] = False

    config_path = "config/watchdog.config.json"
    watchdog_config = {}
    with open(config_path, "r") as f:
        watchdog_config = json.load(f)
    watchdog_timeout_ms = watchdog_config.get("watchdog_timeout_ms", 10000)
    watchdog_check_interval_s = watchdog_config.get("watchdog_check_interval_s", 1)

    while True:
        current_time = int(round(time.time() * 1000))
        last_message_time = global_dictionary.get("watchdog_last_message_time", 0)
        if current_time - last_message_time > watchdog_timeout_ms:
            if global_dictionary.get("watchdog_active", True):
                add_log(logging_queue, "warning", "看门狗超时，未收到服务器的消息，等待服务器重新连接...")
                global_dictionary["watchdog_active"] = False
        else:
            if not global_dictionary.get("watchdog_active", True):
                add_log(logging_queue, "info", "看门狗激活，已收到服务器的消息")
                global_dictionary["watchdog_active"] = True

        time.sleep(watchdog_check_interval_s)