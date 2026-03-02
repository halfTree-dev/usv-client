import multiprocessing
import time
import logging

class LoggerContent:
    def __init__(self, level : str, message : str):
        self.level = level
        self.message = message

def add_log(logging_queue : multiprocessing.Queue, level : str, message : str):
    log_content = LoggerContent(level, message)
    logging_queue.put(log_content)

def logger_process(logging_queue : multiprocessing.Queue):
    logging.basicConfig(
        level=logging.DEBUG,
        format="[%(asctime)s][%(name)s][%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    while True:
        try:
            '''
            NOTE: 注意：此处对于 multiprocessing.Queue 的 get 在队列空时会阻塞
            因此其在没有日志消息时会一直等待，直到有新的日志消息被添加到队列中，这期间不占用 CPU 资源
            所以无需在此加入 time.sleep 来降低 CPU 占用率 （这设计挺不错的）
            '''
            log_message: LoggerContent = logging_queue.get()
            logging.log(getattr(logging, log_message.level.upper()), log_message.message)
        except Exception:
            continue