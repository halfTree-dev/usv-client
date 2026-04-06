"""
processor.py
负责将 rx_message_queue 中的 MQTT 消息进行处理，并根据消息内容调用相应的控制函数来控制无人船的行为
"""

import multiprocessing
import multiprocessing.managers
import json
import time

from src.middleware.status import USVStatus

from src.tools.logger import add_log
from src.service.mqtt import MQTTMessageContent

class USVCommand:
    def __init__(self, command_type : str, command_params : dict):
        self.command_type = command_type
        self.command_params = command_params

def processor_process(rx_message_queue : multiprocessing.Queue,
                      command_queue : multiprocessing.Queue,
                      logging_queue : multiprocessing.Queue,
                      global_dictionary : multiprocessing.managers.DictProxy
                      ):
    global_dictionary["usv_status"] = USVStatus()

    while True:
        try:
            message_content : MQTTMessageContent = rx_message_queue.get()
            add_log(logging_queue, "debug", f"收到 MQTT 消息，主题: {message_content.topic}，内容: {message_content.payload}")

            # 解析命令，具体命令格式见 README.md
            command_data = json.loads(message_content.payload)
            action_type = command_data.get("action_type", "")
            if action_type == "control_command":
                command_type = command_data.get("command", {}).get("command_type", "")
                command_params = command_data.get("command", {}).get("parameters", {})
                if command_type == "motor_control":
                    if command_params and "motor1_set_speed" in command_params and "motor2_set_speed" in command_params:
                        command = USVCommand(command_type, command_params)
                        command_queue.put(command)
                        add_log(logging_queue, "info", f"解析到电机控制命令，参数: {command_params}")
                elif command_type == "camera_control":
                    actions = command_params.get("action", []) if isinstance(command_params, dict) else []
                    if isinstance(actions, str):
                        actions = [actions]
                    if isinstance(actions, list) and len(actions) > 0:
                        command = USVCommand(command_type, {"action": actions})
                        command_queue.put(command)
                        add_log(logging_queue, "info", f"解析到摄像头控制命令，参数: {actions}")
        except:
            continue