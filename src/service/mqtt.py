"""
mqtt.py
实现 MQTT 的发送和接受接口，并将接收到的消息放入共享队列中
"""

import multiprocessing
import multiprocessing.managers
import json
import time
import uuid
import os

from paho.mqtt import client as mqtt_client
from src.tools.logger import add_log

class MQTTMessageContent:
    def __init__(self, topic : str, payload : str):
        self.topic = topic
        self.timestamp = time.time()
        self.payload = payload

def mqtt_process(rx_message_queue : multiprocessing.Queue,
                 tx_message_queue : multiprocessing.Queue,
                 logging_queue : multiprocessing.Queue,
                 global_dictionary : multiprocessing.managers.DictProxy
                 ):
    client_id_path = "config/client_id.txt"
    client_id_val = ""
    if os.path.exists(client_id_path):
        with open(client_id_path, "r") as f:
            client_id_val = f.read().strip()
    else:
        client_id_val = f'{uuid.uuid4()}'
        with open(client_id_path, "w") as f:
            f.write(client_id_val)

    config_path = "config/mqtt.config.json"
    mqtt_config = {}
    with open(config_path, "r") as f:
        mqtt_config = json.load(f)
    broker = mqtt_config.get("broker", "localhost")
    port = mqtt_config.get("port", 1883)
    client_id = f'{mqtt_config.get("client_id_prefix", "usv-client-")}{client_id_val}'
    global_dictionary["client_id"] = client_id

    command_topic = f'{mqtt_config.get("command_topic_prefix", "usv/command/")}{client_id}'
    cert_path = mqtt_config.get("cert_path", "certs/emqxsl-ca.crt")

    user_name = mqtt_config.get("user_name", "usv")
    password_env_name = mqtt_config.get("password_env_name", "MQTT_PASS")
    password = os.getenv(password_env_name, "")


    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            add_log(logging_queue, "info", "成功连接到 MQTT Broker 服务器")
            client.subscribe(topic=command_topic, qos=0)
            add_log(logging_queue, "info", f"订阅 MQTT 主题: {command_topic}")
        else:
            add_log(logging_queue, "error", f"连接 MQTT Broker 服务器失败，返回码: {rc}")
    client = mqtt_client.Client(client_id=client_id)
    client.tls_set(ca_certs=cert_path)
    client.username_pw_set(user_name, password)
    client.on_connect = on_connect

    # 连接到 MQTT Broker，并直到连接成功
    while True:
        try:
            client.connect(broker, port)
            add_log(logging_queue, "info", f"已与 MQTT Broker 建立连接：{broker}:{port}")
            break
        except Exception as e:
            add_log(logging_queue, "warning", f"连接 MQTT Broker 失败（{e}），5 秒后重试...")
            time.sleep(5)

    client.reconnect_delay_set(min_delay=1, max_delay=60)
    client.loop_start()

    def on_message(client, userdata, msg: mqtt_client.MQTTMessage):
        topic = msg.topic
        payload = msg.payload.decode()
        message_content = MQTTMessageContent(topic, payload)
        rx_message_queue.put(message_content)
        global_dictionary["watchdog_last_message_time"] = int(round(time.time() * 1000))
        add_log(logging_queue, "debug", f"收到 MQTT 消息，主题: {topic}，内容: {payload}")

    client.on_message = on_message

    while True:
        try:
            message_content: MQTTMessageContent = tx_message_queue.get()
            client.publish(message_content.topic, message_content.payload, qos=0)
        except Exception:
            continue