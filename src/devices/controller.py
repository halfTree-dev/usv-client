"""
controller.py
负责控制航行器主板的各个外设
"""

import multiprocessing
import multiprocessing.managers
import json
import time
import queue
from periphery import PWM

from src.middleware.status import USVStatus
from src.tools.logger import add_log
from src.middleware.processor import USVCommand

PWM_FREQ = 400  # PWM频率（Hz）
INIT_DUTY_NORMAL = 0.6  # 正常极性下0转速的占空比（1.5ms高电平）
INIT_DELAY_MS = 5000  # 初始化校准时间（ms）
MIN_DUTY_INVERSED = 1 - 0.8  # 正转最快（2ms高电平）→ inverse设置值0.2
MAX_DUTY_INVERSED = 1 - 0.4  # 反转最快（1ms高电平）→ inverse设置值0.6
MID_DUTY_INVERSED = 1 - INIT_DUTY_NORMAL  # 0转速 → inverse设置值0.4

def _speed_to_duty(speed: float) -> float:
    slope = (MIN_DUTY_INVERSED - MAX_DUTY_INVERSED) / 200  # 斜率=(0.2-0.6)/200=-0.002
    duty = MID_DUTY_INVERSED + (speed * slope)
    # 边界限制：确保占空比在0.2~0.6之间
    return round(max(MIN_DUTY_INVERSED, min(MAX_DUTY_INVERSED, duty)), 2)

def motor_setup(status: USVStatus):
    """初始化电机：仅完成状态结构初始化"""
    if "motor1" not in status.motor_data:
        status.motor_data["motor1"] = {
            "set_speed": 0.0,
            "actual_speed": 0.0,
            "duty_cycle": MID_DUTY_INVERSED
        }
    if "motor2" not in status.motor_data:
        status.motor_data["motor2"] = {
            "set_speed": 0.0,
            "actual_speed": 0.0,
            "duty_cycle": MID_DUTY_INVERSED
        }
    if "started" not in status.motor_data:
        status.motor_data["started"] = False

def motor_start(status: USVStatus, local_pwms: dict, logging_queue: multiprocessing.Queue):
    """启动电机：打开PWM通道、配置参数、执行上电校准"""
    status.motor_data["started"] = True
    status.motor_data["motor1"]["set_speed"] = 0
    status.motor_data["motor2"]["set_speed"] = 0
    add_log(logging_queue, "info", "准备启动电机")

    try:
        for index in [0, 1]:
            chip = 1 if index == 0 else 2
            pwm = PWM(chip, 0)
            pwm.frequency = PWM_FREQ
            pwm.polarity = "inversed"
            pwm.duty_cycle = MID_DUTY_INVERSED
            pwm.enable()
            local_pwms[index] = pwm

        time.sleep(INIT_DELAY_MS / 1000)

        status.motor_data["motor1"]["actual_speed"] = 0.0
        status.motor_data["motor1"]["duty_cycle"] = MID_DUTY_INVERSED
        status.motor_data["motor2"]["actual_speed"] = 0.0
        status.motor_data["motor2"]["duty_cycle"] = MID_DUTY_INVERSED

        add_log(logging_queue, "info", "电机初始化和校准完成，已启动")

    except Exception as e:
        add_log(logging_queue, "error", "电机启动失败: " + str(e))
        status.motor_data["started"] = False
        for pwm in local_pwms.values():
            try:
                pwm.close()
            except:
                pass
        local_pwms.clear()

def motor_control(status: USVStatus, command_params: dict, local_pwms: dict, logging_queue: multiprocessing.Queue):
    """控制电机：读取转速指令，转换为占空比并设置PWM"""
    speed_to_set_motor1 = command_params.get("motor1_set_speed", 0)
    speed_to_set_motor2 = command_params.get("motor2_set_speed", 0)
    status.motor_data["motor1"]["set_speed"] = speed_to_set_motor1
    status.motor_data["motor2"]["set_speed"] = speed_to_set_motor2

    try:
        speed1 = max(-100.0, min(100.0, float(speed_to_set_motor1)))
        speed2 = max(-100.0, min(100.0, float(speed_to_set_motor2)))

        duty1 = MID_DUTY_INVERSED
        duty2 = MID_DUTY_INVERSED

        # 处理motor1（index0）：转速→占空比→设置PWM
        if 0 in local_pwms:
            duty1 = _speed_to_duty(speed1)
            local_pwms[0].duty_cycle = duty1
            status.motor_data["motor1"]["actual_speed"] = speed1
            status.motor_data["motor1"]["duty_cycle"] = duty1

        # 处理motor2（index1）：转速→占空比→设置PWM
        if 1 in local_pwms:
            duty2 = _speed_to_duty(speed2)
            local_pwms[1].duty_cycle = duty2
            status.motor_data["motor2"]["actual_speed"] = speed2
            status.motor_data["motor2"]["duty_cycle"] = duty2

        add_log(logging_queue, "info", f"电机控制指令执行: motor1_set_speed={speed1}, motor2_set_speed={speed2}, duty1={duty1}, duty2={duty2}")
    except ValueError:
        add_log(logging_queue, "warn", "无效的转速参数，必须为数字: motor1_set_speed=" + str(speed_to_set_motor1) + ", motor2_set_speed=" + str(speed_to_set_motor2))
        # 参数错误时重置为0转速
        status.motor_data["motor1"]["actual_speed"] = 0.0
        status.motor_data["motor1"]["duty_cycle"] = MID_DUTY_INVERSED
        status.motor_data["motor2"]["actual_speed"] = 0.0
        status.motor_data["motor2"]["duty_cycle"] = MID_DUTY_INVERSED
    except Exception as e:
        add_log(logging_queue, "error", "电机控制失败: " + str(e))

def motor_stop(status: USVStatus, local_pwms: dict, logging_queue: multiprocessing.Queue):
    """停止电机：恢复0转速占空比，关闭PWM通道释放资源"""
    status.motor_data["started"] = False
    status.motor_data["motor1"]["set_speed"] = 0
    status.motor_data["motor2"]["set_speed"] = 0

    try:
        for index, pwm in local_pwms.items():
            pwm.duty_cycle = MID_DUTY_INVERSED
            time.sleep(0.01)
            pwm.close()
        local_pwms.clear()

        status.motor_data["motor1"]["actual_speed"] = 0.0
        status.motor_data["motor1"]["duty_cycle"] = MID_DUTY_INVERSED
        status.motor_data["motor2"]["actual_speed"] = 0.0
        status.motor_data["motor2"]["duty_cycle"] = MID_DUTY_INVERSED
        add_log(logging_queue, "info", "电机已停止并释放资源")
    except Exception as e:
        add_log(logging_queue, "error", "电机停止失败: " + str(e))


def camera_control(command_params: dict,
                   global_dictionary: multiprocessing.managers.DictProxy,
                   logging_queue: multiprocessing.Queue):
    actions = command_params.get("action", [])
    if isinstance(actions, str):
        actions = [actions]
    if not isinstance(actions, list) or len(actions) == 0:
        add_log(logging_queue, "warn", "摄像头控制命令无有效 action，已忽略")
        return

    camera_command = global_dictionary.get("camera_command", {"action": []})
    pending_actions = camera_command.get("action", []) if isinstance(camera_command, dict) else []
    if not isinstance(pending_actions, list):
        pending_actions = []

    pending_actions.extend(actions)
    global_dictionary["camera_command"] = {"action": pending_actions}
    add_log(logging_queue, "info", f"下发摄像头控制命令: {pending_actions}")

def controller_process(command_queue : multiprocessing.Queue,
                       logging_queue : multiprocessing.Queue,
                       global_dictionary : multiprocessing.managers.DictProxy):

    while global_dictionary.get("usv_status", None) is None:
        time.sleep(1)

    status = global_dictionary.get("usv_status", None)
    motor_setup(status)
    global_dictionary["usv_status"] = status

    while not global_dictionary.get("watchdog_active", False):
        time.sleep(1)

    local_pwms = {}

    status = global_dictionary.get("usv_status", None)
    motor_start(status, local_pwms, logging_queue)
    global_dictionary["usv_status"] = status

    while True:
        try:
            status = global_dictionary.get("usv_status", None)
            try:
                command : USVCommand = command_queue.get(timeout=0.1)
                if command.command_type == "motor_control":
                    motor_control(status, command.command_params, local_pwms, logging_queue)
                    global_dictionary["usv_status"] = status
                elif command.command_type == "camera_control":
                    camera_control(command.command_params, global_dictionary, logging_queue)
            except queue.Empty:
                pass

            if status is None:
                continue
            current_watchdog = global_dictionary.get("watchdog_active", False)
            motors_started = status.motor_data.get("started", False)
            if not current_watchdog and motors_started:
                motor_stop(status, local_pwms, logging_queue)
                global_dictionary["usv_status"] = status

            if current_watchdog and not motors_started:
                motor_start(status, local_pwms, logging_queue)
                global_dictionary["usv_status"] = status

        except Exception as e:
            add_log(logging_queue, "warn", "Error in controller_process: " + str(e))
            time.sleep(0.1)