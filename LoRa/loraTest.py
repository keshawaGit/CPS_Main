import serial
import time

# Open serial connection
ser = serial.Serial('/dev/ttyAMA0', 9600, timeout=1)

def send_at_command(command):
    ser.write((command + '\r\n').encode())
    time.sleep(0.5)
    response = ser.read_all().decode()
    return response

# Test basic communication
print(send_at_command('AT'))
print(send_at_command('AT+VER'))