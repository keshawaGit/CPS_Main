#!/bin/bash
sleep 30
udevadm settle

if [ -f /home/thermalcam/disable_autostart ]; then
    echo "Autostart disabled due to presence of disable_autostart file." >> /home/thermalcam/bootlog.txt
    exit 0
fi

echo "Booting at $(date)" >> /home/thermalcam/bootlog.txt
export DISPLAY=:0
echo "USB devices:" >> /home/thermalcam/bootlog.txt
lsusb >> /home/thermalcam/bootlog.txt

source /home/thermalcam/depthaienv/bin/activate
cd /home/thermalcam/CPS_Main2

MAX_RETRIES=5
RETRY_DELAY=5
COUNT=0
SUCCESS=0

while [[ $COUNT -lt $MAX_RETRIES ]]; do
    echo "Running main.py (attempt $((COUNT+1)))..." >> /home/thermalcam/bootlog.txt

    # Run main.py in background
    python main.py >> /home/thermalcam/bootlog.txt 2>&1 &
    PID=$!

    # Start a monitor to detect the X_LINK_ERROR message
    (
        tail -n0 -F /home/thermalcam/bootlog.txt | \
        while read -r LINE; do
            if [[ "$LINE" == *"ERROR - Error getting frame data: Communication exception - possible device error/misconfiguration. Original message 'Couldn't read data from stream: 'out' (X_LINK_ERROR)'"* ]]; then
                echo "Detected X_LINK_ERROR. Killing main.py (PID $PID)..." >> /home/thermalcam/bootlog.txt
                kill -9 "$PID"
                break
            fi
        done
    ) &
    MONITOR_PID=$!

    wait $PID
    EXIT_CODE=$?

    # Kill monitor if it's still alive
    kill $MONITOR_PID 2>/dev/null

    if [[ $EXIT_CODE -eq 0 ]]; then
        echo "main.py completed successfully at $(date)" >> /home/thermalcam/bootlog.txt
        SUCCESS=1
        break
    else
        echo "main.py failed with exit code $EXIT_CODE at $(date)" >> /home/thermalcam/bootlog.txt
        ((COUNT++))
        echo "Retrying in $RETRY_DELAY seconds..." >> /home/thermalcam/bootlog.txt
        sleep $RETRY_DELAY
    fi
done

if [[ $SUCCESS -eq 0 ]]; then
    echo "main.py failed after $MAX_RETRIES attempts." >> /home/thermalcam/bootlog.txt
fi
