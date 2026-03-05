"""
register.py
注册该无人船到服务器
NOTE: 注册原理类似于看门狗，服务器会定期检查该无人船是否在线，如果无人船在一定时间内没有发送注册消息，则认为该无人船离线了
故本进程会用于定期发送注册消息到服务器，以保持无人船在线状态
"""

import multiprocessing
import multiprocessing.managers
import json
import time

from src.tools.logger import add_log

from src.service.mqtt import MQTTMessageContent

def register_process(tx_message_queue : multiprocessing.Queue,
                     logging_queue : multiprocessing.Queue,
                     global_dictionary : multiprocessing.managers.DictProxy
                     ):
    config_path = "config/register.config.json"
    register_config = {}
    with open(config_path, "r") as f:
        register_config = json.load(f)
    register_topic = register_config.get("register_topic", "usv/register/")
    register_time_gap = register_config.get("register_time_gap_s", 3)

    client_id = None
    while client_id is None:
        client_id = global_dictionary.get("client_id", None)
        time.sleep(1)
    add_log(logging_queue, "info", f"客户端 ID: {client_id}，准备向服务器注册")

    while True:
        try:
            register_content = {
                "action_type": "register",
                "client_id": client_id,
                "timestamp": int(round(time.time() * 1000))
            }
            message_content = MQTTMessageContent(register_topic, json.dumps(register_content))
            tx_message_queue.put(message_content)
            add_log(logging_queue, "debug", "发送注册消息到服务器")
        except Exception:
            add_log(logging_queue, "error", "发送注册消息失败")
        time.sleep(register_time_gap)