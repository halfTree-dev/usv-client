import time

class USVStatus:
    def __init__(self):
        self.motor_data = {
            "started": False,
            "motor1": {
                "set_speed": 0,
                "actual_speed": 0
            },
            "motor2": {
                "set_speed": 0,
                "actual_speed": 0
            }
        }
        self.gnss_data = {
            # $GPGGA
            "utc_time": "",
            "latitude": "",
            "latitude_dir": "",
            "longitude": "",
            "longitude_dir": "",
            "gps_status": 0,
            "satellites": 0,
            "hdop": 0,
            "altitude": 0,
        }
        self.battery_data = {
            "battery1": {
                "soc": 0
            },
            "battery2": {
                "soc": 0
            }
        }
        self.last_update_time = 0
    def to_dict(self):
        return {
            "motor_data": self.motor_data,
            "gnss_data": self.gnss_data,
            "battery_data": self.battery_data,
            "last_update_time": int(round(time.time() * 1000))
        }