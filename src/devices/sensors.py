"""
sensors.py
负责检查并读取无人船上的各类传感器数据，并将传感器数据更新到全局状态字典中
"""

import multiprocessing
import multiprocessing.managers
import time

from src.tools.logger import add_log

def sensors_process(logging_queue : multiprocessing.Queue,
                    global_dictionary : multiprocessing.managers.DictProxy):
    while True:
        time.sleep(1)