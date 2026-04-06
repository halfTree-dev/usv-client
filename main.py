"""
main.py
无人船客户端主程序，负责启动各个进程并进行进程间通信
"""

import multiprocessing
import time
import sys

from src.tools.logger import logger_process
from src.service.register import register_process
from src.service.mqtt import mqtt_process
from src.middleware.processor import processor_process
from src.devices.controller import controller_process
from src.devices.sensors import sensors_process
from src.service.boardcast import boardcast_process
from src.service.watchdog import watchdog_process
from src.devices.camera import camera_process

if __name__ == "__main__":
    rx_message_queue = multiprocessing.Queue()
    tx_message_queue = multiprocessing.Queue()
    logging_queue = multiprocessing.Queue()
    command_queue = multiprocessing.Queue()

    with multiprocessing.Manager() as manager:
        global_dictionary = manager.dict()

        processes = []

        p_list = [
             ("Logger", multiprocessing.Process(target=logger_process, args=(logging_queue,), daemon=True)),
             ("MQTT", multiprocessing.Process(target=mqtt_process, args=(rx_message_queue, tx_message_queue, logging_queue, global_dictionary), daemon=True)),
             ("Register", multiprocessing.Process(target=register_process, args=(tx_message_queue, logging_queue, global_dictionary), daemon=True)),
             ("Processor", multiprocessing.Process(target=processor_process, args=(rx_message_queue, command_queue, logging_queue, global_dictionary), daemon=True)),
             ("Controller", multiprocessing.Process(target=controller_process, args=(command_queue, logging_queue, global_dictionary), daemon=True)),
             ("Sensor", multiprocessing.Process(target=sensors_process, args=(logging_queue, global_dictionary), daemon=True)),
             ("Boardcast", multiprocessing.Process(target=boardcast_process, args=(tx_message_queue, logging_queue, global_dictionary), daemon=True)),
             ("Watchdog", multiprocessing.Process(target=watchdog_process, args=(global_dictionary, logging_queue), daemon=True)),
             ("Camera", multiprocessing.Process(target=camera_process, args=(logging_queue, global_dictionary), daemon=True))
        ]

        for name, p in p_list:
            p.start()
            processes.append((name, p))
            print(f"启动子进程: {name}，PID: {p.pid}")

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("KeyboardInterrupt: 正在终止无人船控制程序")
            for name, p in processes:
                p.terminate()
                p.join(timeout=1)
                print(f"已终止进程: {name}，PID: {p.pid}")
        finally:
            print("再见！朋友！")
            sys.exit(0)