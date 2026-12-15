#!/bin/sh
# Runs on the QNX target, as root, from the folder holding winky, lampd, intentd, dashboard.html,
# route.json and route.txt. Starts the lamp and the signal core in the background and returns.
# plant (balance-bot) also serves port 8790 on this target: only one demo can run at a time.
for p in intentd winky lampd plant controller aiload llmload; do slay -Q "$p" >/dev/null 2>&1; done; true
sleep 1
nohup ./lampd > lampd.log 2>&1 &
sleep 1
nohup ./winky > winky.log 2>&1 &
sleep 1
nohup ./intentd > intentd.log 2>&1 &
sleep 1
./intentd -t | tail -1
cat lampd.log winky.log intentd.log
ls -l /dev/indicator
pidin -F "%a %b %N %p %J" | grep -E "winky|lampd|intentd|^ +pid"; true
echo "Winky: target port 8790 (http://localhost:8791 from the Mac)"
