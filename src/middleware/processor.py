"""
processor.py
负责将 rx_message_queue 中的 MQTT 消息进行处理，并根据消息内容调用相应的控制函数来控制无人船的行为
"""

import multiprocessing
import multiprocessing.managers
import json
import time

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
    while True:
        time.sleep(1)