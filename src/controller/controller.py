"""
controller.py
负责控制航行器主板的各个外设
"""

import multiprocessing
import multiprocessing.managers
import json
import time

from src.tools.logger import add_log
from src.middleware.processor import USVCommand

def controller_process(command_queue : multiprocessing.Queue,
                       logging_queue : multiprocessing.Queue,
                       global_dictionary : multiprocessing.managers.DictProxy):
    while True:
        time.sleep(1)