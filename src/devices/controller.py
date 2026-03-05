"""
controller.py
负责控制航行器主板的各个外设
"""

import multiprocessing
import multiprocessing.managers
import json
import time
import queue

from src.middleware.status import USVStatus
from src.tools.logger import add_log
from src.middleware.processor import USVCommand

def motor_setup(status: USVStatus):
    # TODO: 这里添加电机的初始化代码
    pass

def motor_start(status: USVStatus):
    # TODO: 这里添加电机的启动代码，开启电机并校准
    status.motor_data["started"] = True
    status.motor_data["motor1"]["set_speed"] = 0
    status.motor_data["motor2"]["set_speed"] = 0
    time.sleep(3)
    pass

def motor_control(status: USVStatus, command_params : dict):
    # TODO: 这里添加电机控制代码，读取速度参数并设置电机速度
    speed_to_set_motor1 = command_params.get("motor1_set_speed", 0)
    speed_to_set_motor2 = command_params.get("motor2_set_speed", 0)
    status.motor_data["motor1"]["set_speed"] = speed_to_set_motor1
    status.motor_data["motor2"]["set_speed"] = speed_to_set_motor2
    pass

def motor_stop(status: USVStatus):
    # TODO: 这里添加电机的停止代码，停止电机
    status.motor_data["started"] = False
    status.motor_data["motor1"]["set_speed"] = 0
    status.motor_data["motor2"]["set_speed"] = 0
    pass

def controller_process(command_queue : multiprocessing.Queue,
                       logging_queue : multiprocessing.Queue,
                       global_dictionary : multiprocessing.managers.DictProxy):

    motor_setup(global_dictionary.get("usv_status", None))
    while not global_dictionary.get("watchdog_active", False):
        time.sleep(1)
    motor_start(global_dictionary.get("usv_status", None))

    while True:
        try:
            status = global_dictionary.get("usv_status", None)
            try:
                command : USVCommand = command_queue.get(timeout=0.1)
                if command.command_type == "motor_control":
                    motor_control(status, command.command_params)
                    global_dictionary["usv_status"] = status
            except queue.Empty:
                pass

            if status is None:
                continue
            current_watchdog = global_dictionary.get("watchdog_active", False)
            motors_started = status.motor_data.get("started", False)

            if not current_watchdog and motors_started:
                motor_stop(status)
                global_dictionary["usv_status"] = status
            elif current_watchdog and not motors_started:
                motor_start(status)
                global_dictionary["usv_status"] = status

        except Exception as e:
            add_log(logging_queue, "warn", "Error in controller_process: " + str(e))
            time.sleep(0.1)