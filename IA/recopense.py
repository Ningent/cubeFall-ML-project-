import platform
import pyautogui
import os
import time

print ("recopense.py -> from py")
OS = platform.system()
width, height = pyautogui.size()
print(f"milieu -> ({width / 2},{height / 2})")

cond = False

while True:
    try:
        with open("action.txt", "r") as file:
            read = file.read().strip()
    except FileNotFoundError:
        read = ""

    if read == "click":
        if OS in ["Windows", "Darwin", "Linux"]:
            print(f"OS -> {OS}")
            pyautogui.click(width / 2, height / 2)
            print(f"Click true POS -> ({width / 2}, {height /2})")
        elif OS == "Android":
            packageName = 'accessibilityservice.ARM'
            os.system(f'adb shell monkey -p {packageName} -c android.intent.category.LAUNCHER 1')
            print(f"{packageName} run -> true || python")
    else:
        if not cond:
            print("else -> true")
            print(f"action.txt -> {read}")
            cond = True