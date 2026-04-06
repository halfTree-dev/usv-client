"""
boardcast.py
无人船广播进程，负责定期向服务器发送无人船的状态信息，以便服务器能够实时监控无人船的状态
"""

import multiprocessing
import multiprocessing.managers
import time
import json

from src.service.mqtt import MQTTMessageContent
from src.tools.logger import add_log

def boardcast_process(tx_message_queue : multiprocessing.Queue,
                      logging_queue : multiprocessing.Queue,
                      global_dictionary : multiprocessing.managers.DictProxy):
    config_path = "config/boardcast.config.json"
    boardcast_config = {}
    with open(config_path, "r") as f:
        boardcast_config = json.load(f)
    status_topic_prefix = boardcast_config.get("status_topic_prefix", "usv/status/")
    camera_topic_prefix = boardcast_config.get("camera_topic_prefix", "usv/camera/")
    boardcast_interval_s = boardcast_config.get("boardcast_interval_s", 1)

    client_id = None
    while client_id is None:
        client_id = global_dictionary.get("client_id", None)
        time.sleep(1)

    while True:
        status = global_dictionary.get("usv_status", None)
        camera_state = global_dictionary.get("camera_state", None)

        # TODO: 之后采用增量更新逻辑，当前先全部更新，后续优化为只更新变化的部分

        if status is not None and global_dictionary.get("watchdog_active", False):
            status_content = {
                "action_type": "status_update",
                "client_id": client_id,
                "timestamp": int(round(time.time() * 1000)),
                "data": status.to_dict()
            }
            message_content = MQTTMessageContent(status_topic_prefix + client_id, json.dumps(status_content))
            tx_message_queue.put(message_content)
            add_log(logging_queue, "debug", f"广播无人船状态到服务器，内容: {status_content}")

        if isinstance(camera_state, dict) and camera_state.get("send_flag", False):
            image_payload = camera_state.get("image", None)
            if image_payload is not None:
                message_content = MQTTMessageContent(camera_topic_prefix + client_id, image_payload)
                tx_message_queue.put(message_content)
                add_log(logging_queue, "debug", f"广播摄像头图像数据到服务器，长度: {len(image_payload)} bytes")

            camera_state["send_flag"] = False
            camera_state["image"] = None
            global_dictionary["camera_state"] = camera_state
        time.sleep(boardcast_interval_s)