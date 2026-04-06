import json
import multiprocessing
import multiprocessing.managers
import os
import time

import cv2
from cv2.typing import MatLike

from src.middleware.status import USVStatus
from src.tools.logger import add_log

def _open_camera_capture(camera_state: dict,
                         camera_device_path: str,
                         logging_queue: multiprocessing.Queue) -> bool:
    if camera_state.get("capture") is not None and camera_state["capture"].isOpened():
        return True

    capture = cv2.VideoCapture(camera_device_path)
    if not capture.isOpened():
        add_log(logging_queue, "warning", f"无法打开摄像头设备: {camera_device_path}")
        return False

    add_log(logging_queue, "info", f"摄像头设备已连接: {camera_device_path}")
    camera_state["capture"] = capture
    return True


def capture_frame(camera_state: dict,
                  camera_device_path: str,
                  logging_queue: multiprocessing.Queue,
                  global_dictionary: multiprocessing.managers.DictProxy,
                  output_path: str = "") -> str:
    if not _open_camera_capture(camera_state, camera_device_path, logging_queue):
        return ""

    # camera_state["capture"].grab()
    # camera_state["capture"].grab()

    # TODO: 出于未知原因，当前端不断发送捕获命令时，连续三张图片都将完全一致，而过了第三张图片后才会截取到实际摄像头画面，然后又进入如此”三张循环“
    # TODO: 这导致前端要连续发送三次 capture 命令才能获取最新帧，接下来应当尝试解决该问题

    ok, frame = camera_state["capture"].read()
    if not ok:
        add_log(logging_queue, "warning", "读取摄像头帧失败")
        return ""

    if not output_path:
        timestamp = int(round(time.time() * 1000))
        output_path = f"data/capture/frame_{timestamp}.jpg"

    ouput_file_name = f"capture_frame_{int(round(time.time() * 1000))}.jpg"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    if cv2.imwrite(os.path.join(os.path.dirname(output_path), ouput_file_name), frame):
        add_log(logging_queue, "info", f"抓拍成功: {output_path}")
        return output_path

    add_log(logging_queue, "warning", f"抓拍保存失败: {output_path}")
    return ""


def start_recording(camera_state: dict,
                    camera_device_path: str,
                    camera_device_get_frame_rate: int,
                    logging_queue: multiprocessing.Queue,
                    output_path: str = "") -> str:
    if camera_state.get("recording", False):
        return camera_state.get("record_file_path", "")

    if not _open_camera_capture(camera_state, camera_device_path, logging_queue):
        return ""

    capture = camera_state["capture"]
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480

    if not output_path:
        timestamp = int(round(time.time() * 1000))
        output_path = f"data/camera/recording_{timestamp}.mp4"

    output_file_name = f"recording_{int(round(time.time() * 1000))}.mp4"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fourcc = cv2.VideoWriter.fourcc('M', 'P', '4', 'V')
    writer = cv2.VideoWriter(os.path.join(os.path.dirname(output_path), output_file_name), fourcc, camera_device_get_frame_rate, (width, height))
    if not writer.isOpened():
        add_log(logging_queue, "warning", f"无法创建视频文件: {output_path}")
        return ""

    camera_state["writer"] = writer
    camera_state["recording"] = True
    camera_state["paused"] = False
    camera_state["record_file_path"] = output_path
    add_log(logging_queue, "info", f"开始录像: {output_path}")
    return output_path

def _update_recording_frame(camera_state: dict,
                            logging_queue: multiprocessing.Queue):
    if not camera_state.get("recording", False) or camera_state.get("paused", False):
        return

    capture = camera_state.get("capture")
    writer = camera_state.get("writer")
    if capture is None or writer is None:
        return

    ok, frame = capture.read()
    if ok:
        writer.write(frame)
    else:
        add_log(logging_queue, "warning", "录像中读取帧失败")

def pause_recording(camera_state: dict,
                    logging_queue: multiprocessing.Queue,
                    pause: bool = True) -> bool:
    if not camera_state.get("recording", False):
        return False
    camera_state["paused"] = pause
    add_log(logging_queue, "info", "录像已暂停" if pause else "录像已恢复")
    return True


def end_recording(camera_state: dict,
                  logging_queue: multiprocessing.Queue) -> str:
    writer = camera_state.get("writer")
    if writer is not None:
        writer.release()
    camera_state["writer"] = None

    if not camera_state.get("recording", False):
        return ""

    camera_state["recording"] = False
    camera_state["paused"] = False
    record_file_path = camera_state.get("record_file_path", "")
    add_log(logging_queue, "info", f"结束录像: {record_file_path}")
    return record_file_path

def _cleanup_camera(camera_state: dict):
    writer = camera_state.get("writer")
    if writer is not None:
        writer.release()
    capture = camera_state.get("capture")
    if capture is not None:
        capture.release()
    camera_state["writer"] = None
    camera_state["capture"] = None

def send_camera_frame(frame: MatLike, global_dictionary : multiprocessing.managers.DictProxy):
    ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if not ok:
        return

    camera_state_content = {
        "image": encoded.tobytes(),
        "timestamp": int(round(time.time() * 1000)),
        "send_flag": True
    }
    global_dictionary["camera_state"] = camera_state_content


def _handle_camera_commands(camera_state: dict,
                            camera_device_path: str,
                            camera_device_get_frame_rate: int,
                            camera_device_capture_output_path: str,
                            camera_device_record_output_path: str,
                            global_dictionary: multiprocessing.managers.DictProxy,
                            logging_queue: multiprocessing.Queue):
    def _build_record_output_path(record_root: str) -> str:
        timestamp = int(round(time.time() * 1000))
        if record_root.endswith(".mp4"):
            return record_root
        os.makedirs(record_root, exist_ok=True)
        return os.path.join(record_root, f"recording_{timestamp}.mp4")
    camera_command = global_dictionary.get("camera_command", {"action": []})
    actions = camera_command.get("action", []) if isinstance(camera_command, dict) else []

    if isinstance(actions, str):
        actions = [actions]
    if not isinstance(actions, list) or len(actions) == 0:
        return

    for action in actions:
        if action == "capture":
            if _open_camera_capture(camera_state, camera_device_path, logging_queue):
                ok, frame = camera_state["capture"].read()
                if ok:
                    send_camera_frame(frame, global_dictionary)
                    capture_frame(camera_state, camera_device_path, logging_queue, global_dictionary, camera_device_capture_output_path)
                else:
                    add_log(logging_queue, "warning", "摄像头抓拍失败，无法发送图像")
        elif action == "record_start":
            output_path = _build_record_output_path(camera_device_record_output_path)
            start_recording(
                camera_state,
                camera_device_path,
                camera_device_get_frame_rate,
                logging_queue,
                output_path,
            )
        elif action == "record_stop":
            end_recording(camera_state, logging_queue)
        elif action == "record_pause":
            pause_recording(camera_state, logging_queue, not camera_state.get("paused", False))
        else:
            add_log(logging_queue, "warning", f"未知摄像头动作: {action}")

    global_dictionary["camera_command"] = {"action": []}

def camera_process(logging_queue : multiprocessing.Queue,
                   global_dictionary : multiprocessing.managers.DictProxy):

    config_path = "config/camera.config.json"
    camera_config = {}
    with open(config_path, "r") as f:
        camera_config = json.load(f)
    camera_device_path = camera_config.get("camera_device_path", "/dev/video0")
    camera_device_get_frame_rate = camera_config.get("camera_device_get_frame_rate", 30)
    camera_device_capture_output_path = camera_config.get("camera_device_capture_output_path", "./data/capture/")
    camera_device_record_output_path = camera_config.get("camera_device_record_output_path", "./data/record/")
    camera_capture_interval_s = 1 / max(1, int(camera_device_get_frame_rate))

    camera_state = {
        "capture": None,
        "writer": None,
        "recording": False,
        "paused": False,
        "record_file_path": "",
    }
    global_dictionary["camera_state"] = {
        "image": None,
        "timestamp": 0,
        "send_flag": False,
    }
    global_dictionary["camera_command"] = {"action": []}

    _open_camera_capture(camera_state, camera_device_path, logging_queue)
    add_log(logging_queue, "info", "摄像头进程启动")

    next_frame_deadline = time.monotonic()
    while True:
        now = time.monotonic()
        if now < next_frame_deadline:
            time.sleep(next_frame_deadline - now)
        elif now - next_frame_deadline > camera_capture_interval_s * 2:
            next_frame_deadline = now

        try:
            status: USVStatus = global_dictionary.get("usv_status", None)
            if status is None:
                next_frame_deadline += camera_capture_interval_s
                continue
            
            # 从全局字典中获取摄像头控制命令并处理
            _handle_camera_commands(
                camera_state,
                camera_device_path,
                camera_device_get_frame_rate,
                camera_device_capture_output_path,
                camera_device_record_output_path,
                global_dictionary,
                logging_queue,
            )
            # 如果正在录像且未暂停，则继续写入当前帧到录像文件
            _update_recording_frame(camera_state, logging_queue)

        except Exception as e:
            add_log(logging_queue, "warning", "有摄像头错误发生" + str(e))
            _cleanup_camera(camera_state)

        next_frame_deadline += camera_capture_interval_s